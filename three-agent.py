import json
import os
from dotenv import load_dotenv

from agno.agent import Agent
from agno.models.google import Gemini
from agno.tools.reasoning import ReasoningTools
from agno.memory.v2.memory import Memory
from agno.memory.v2.db.sqlite import SqliteMemoryDb

# Required fields & defaults
REQUIRED_FIELDS = ["width", "length", "height", "style"]
DEFAULTS = {
    "width": 18.0,   # <-- Add your preferred default width here
    "length": 22.0,  # <-- Add your preferred default length here
    "height": 9.0,
    "style": "living room"
}

REFERENCE_HTML_EXAMPLE = """
<!-- Example HTML here -->
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>3D Room Architecture Simulation</title>
    <style>
        body { margin: 0; overflow: hidden; font-family: 'Inter', sans-serif; background-color: #111; }
        canvas { display: block; }
        .info {
            position: absolute;
            top: 10px;
            left: 10px;
            color: white;
            background-color: rgba(0, 0, 0, 0.5);
            padding: 10px 15px;
            border-radius: 8px;
            font-size: 14px;
            max-width: 250px;
        }
    </style>
</head>
<body>

    <div class="info">
        <strong>Controls:</strong><br>
        - <strong>Rotate:</strong> Click and drag<br>
        - <strong>Zoom:</strong> Scroll wheel
    </div>

    <script async src="https://unpkg.com/es-module-shims@1.6.3/dist/es-module-shims.js"></script>
    <script type="importmap">
    {
        "imports": {
            "three": "https://cdn.jsdelivr.net/npm/three@0.157.0/build/three.module.js",
            "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.157.0/examples/jsm/"
        }
    }
    </script>

    <script type="module">
        import * as THREE from 'three';
        import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

        // --- BASIC SETUP ---
        // Scene: This is the container for all our 3D objects.
        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0x1a1a2a); // A dark blue to represent the night sky

        // Camera: This is the viewer's eye.
        // PerspectiveCamera(field of view, aspect ratio, near clipping plane, far clipping plane)
        const camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 1000);
        camera.position.set(8, 6, 12); // Position the camera to get a good view of the room

        // Renderer: This does the work of drawing the scene onto the canvas.
        const renderer = new THREE.WebGLRenderer({ antialias: true });
        renderer.setSize(window.innerWidth, window.innerHeight);
        renderer.shadowMap.enabled = true; // Enable shadows
        renderer.shadowMap.type = THREE.PCFSoftShadowMap;
        document.body.appendChild(renderer.domElement);

        // Controls: Allow mouse interaction (orbit, zoom, pan).
        const controls = new OrbitControls(camera, renderer.domElement);
        controls.enableDamping = true; // Makes the movement smoother
        controls.dampingFactor = 0.05;
        controls.target.set(0, 2, 0); // Make controls orbit around the center of the room floor

        // --- LIGHTING ---
        // Ambient Light: Provides a soft, even light to the entire scene.
        const ambientLight = new THREE.AmbientLight(0x404040, 1.5); // (color, intensity)
        scene.add(ambientLight);

        // Directional Light: Simulates a main light source (like moonlight from the window).
        const directionalLight = new THREE.DirectionalLight(0x9cb8e3, 1);
        directionalLight.position.set(-10, 10, 5);
        directionalLight.castShadow = true;
        directionalLight.shadow.camera.top = 15;
        directionalLight.shadow.camera.bottom = -15;
        directionalLight.shadow.camera.left = -15;
        directionalLight.shadow.camera.right = 15;
        directionalLight.shadow.mapSize.width = 2048;
        directionalLight.shadow.mapSize.height = 2048;
        scene.add(directionalLight);

        // Recessed Ceiling Lights
        function createCeilingLight(x, z) {
            const light = new THREE.PointLight(0xffeedd, 0.8, 15, 2);
            light.position.set(x, 9.8, z);
            light.castShadow = true;
            scene.add(light);
            
            const bulbGeo = new THREE.SphereGeometry(0.2, 16, 16);
            const bulbMat = new THREE.MeshBasicMaterial({ color: 0xffeedd });
            const bulb = new THREE.Mesh(bulbGeo, bulbMat);
            bulb.position.copy(light.position);
            scene.add(bulb);
        }
        createCeilingLight(-4, -4);
        createCeilingLight(4, -4);
        createCeilingLight(-4, 4);
        createCeilingLight(4, 4);
        
        // Fireplace Light
        const fireplaceLight = new THREE.PointLight(0xff8c00, 1.5, 10, 2);
        fireplaceLight.position.set(0, 1.5, -9.2);
        fireplaceLight.castShadow = true;
        scene.add(fireplaceLight);

        // Floor Lamp Light
        const lampLight = new THREE.PointLight(0xfff0c4, 1, 12, 2);
        lampLight.position.set(6, 6.5, 2);
        lampLight.castShadow = true;
        scene.add(lampLight);

        // --- MATERIALS ---
        // We define materials here to reuse them for different objects.
        const woodFloorMaterial = new THREE.MeshStandardMaterial({ color: 0x8B4513, roughness: 0.6, metalness: 0.1 });
        const wallMaterial = new THREE.MeshStandardMaterial({ color: 0xd3d3d3, roughness: 0.8 });
        const sofaMaterial = new THREE.MeshStandardMaterial({ color: 0xeae6d9, roughness: 0.9 });
        const tableFrameMaterial = new THREE.MeshStandardMaterial({ color: 0x222222, roughness: 0.4, metalness: 0.8 });
        const glassMaterial = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.1, metalness: 0.2, transparent: true, opacity: 0.2 });
        const bookshelfMaterial = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.7 });
        const lampshadeMaterial = new THREE.MeshStandardMaterial({ color: 0xfff8e1, emissive: 0xfff0c4, emissiveIntensity: 0.1 });


        // --- ROOM ARCHITECTURE ---
        const roomSize = { width: 20, depth: 20, height: 10 };

        // Floor
        const floorGeometry = new THREE.PlaneGeometry(roomSize.width, roomSize.depth);
        const floor = new THREE.Mesh(floorGeometry, woodFloorMaterial);
        floor.rotation.x = -Math.PI / 2; // Rotate the plane to be horizontal
        floor.receiveShadow = true;
        scene.add(floor);

        // Walls
        const wallThickness = 0.5;
        function createWall(width, height, depth, x, y, z, rotationY = 0) {
            const wallGeo = new THREE.BoxGeometry(width, height, depth);
            const wall = new THREE.Mesh(wallGeo, wallMaterial);
            wall.position.set(x, y, z);
            wall.rotation.y = rotationY;
            wall.castShadow = true;
            wall.receiveShadow = true;
            scene.add(wall);
            return wall;
        }
        // Back wall (with bookshelf)
        createWall(roomSize.width, roomSize.height, wallThickness, 0, roomSize.height / 2, -roomSize.depth / 2);
        // Right wall
        createWall(roomSize.depth, roomSize.height, wallThickness, roomSize.width / 2, roomSize.height / 2, 0, Math.PI / 2);
        // Left wall (window wall)
        createWall(roomSize.depth, roomSize.height, wallThickness, -roomSize.width / 2, roomSize.height / 2, 0, Math.PI / 2);

        // Ceiling
        const ceilingGeometry = new THREE.PlaneGeometry(roomSize.width, roomSize.depth);
        const ceiling = new THREE.Mesh(ceilingGeometry, wallMaterial);
        ceiling.rotation.x = Math.PI / 2;
        ceiling.position.y = roomSize.height;
        ceiling.receiveShadow = true;
        scene.add(ceiling);

        // --- FURNITURE ---

        // L-Shaped Sofa
        const sofaGroup = new THREE.Group();
        const mainSofaGeo = new THREE.BoxGeometry(8, 2.5, 3.5);
        const mainSofa = new THREE.Mesh(mainSofaGeo, sofaMaterial);
        mainSofa.position.set(0, 1.25, 3);
        mainSofa.castShadow = true;
        mainSofa.receiveShadow = true;
        sofaGroup.add(mainSofa);

        const chaiseGeo = new THREE.BoxGeometry(3.5, 2.5, 6);
        const chaise = new THREE.Mesh(chaiseGeo, sofaMaterial);
        chaise.position.set(-5.75, 1.25, 1.25);
        chaise.castShadow = true;
        chaise.receiveShadow = true;
        sofaGroup.add(chaise);
        scene.add(sofaGroup);
        sofaGroup.position.x = 2;

        // Coffee Table
        const tableGroup = new THREE.Group();
        const tableTopGeo = new THREE.BoxGeometry(5, 0.2, 3);
        const tableTop = new THREE.Mesh(tableTopGeo, glassMaterial);
        tableTop.position.y = 1.5;
        tableTop.castShadow = true;
        tableGroup.add(tableTop);

        const tableFrameGeo = new THREE.BoxGeometry(4.8, 1.4, 2.8);
        const tableFrame = new THREE.Mesh(tableFrameGeo, tableFrameMaterial);
        tableFrame.position.y = 0.7;
        tableFrame.castShadow = true;
        tableFrame.receiveShadow = true;
        tableGroup.add(tableFrame);
        tableGroup.position.set(0, 0, 3);
        scene.add(tableGroup);

        // Bookshelf
        const bookshelfGroup = new THREE.Group();
        const shelfThickness = 0.2;
        const shelfWidth = 12;
        const shelfDepth = 1.5;
        const shelfSpacing = 2;

        // Vertical supports
        for (let i = -1; i <= 1; i += 2) {
            const supportGeo = new THREE.BoxGeometry(shelfThickness, roomSize.height, shelfDepth);
            const support = new THREE.Mesh(supportGeo, bookshelfMaterial);
            support.position.set(i * (shelfWidth / 2 - shelfThickness / 2), roomSize.height / 2, 0);
            support.castShadow = true;
            support.receiveShadow = true;
            bookshelfGroup.add(support);
        }
        
        // Shelves
        for (let i = 0; i < 5; i++) {
            const shelfGeo = new THREE.BoxGeometry(shelfWidth, shelfThickness, shelfDepth);
            const shelf = new THREE.Mesh(shelfGeo, bookshelfMaterial);
            shelf.position.y = i * shelfSpacing + 1;
            shelf.castShadow = true;
            shelf.receiveShadow = true;
            bookshelfGroup.add(shelf);
        }
        
        // Books (simple representation)
        for (let i = 0; i < 4; i++) { // For each shelf
            for (let j = 0; j < 15; j++) { // Number of books
                const bookHeight = 1.5 + Math.random() * 0.4;
                const bookGeo = new THREE.BoxGeometry(0.5, bookHeight, 1.2);
                const bookMat = new THREE.MeshStandardMaterial({ color: new THREE.Color(Math.random(), Math.random(), Math.random()), roughness: 0.9 });
                const book = new THREE.Mesh(bookGeo, bookMat);
                book.castShadow = true;
                book.position.set(-shelfWidth/2 + 1 + j * 0.7, i * shelfSpacing + 1 + bookHeight/2, 0);
                bookshelfGroup.add(book);
            }
        }
        bookshelfGroup.position.set(0, 0, -9.2);
        scene.add(bookshelfGroup);
        
        // Fireplace opening
        const fireplaceGeo = new THREE.BoxGeometry(4, 2, 1.5);
        const fireplaceMat = new THREE.MeshBasicMaterial({ color: 0x111111 });
        const fireplaceOpening = new THREE.Mesh(fireplaceGeo, fireplaceMat);
        fireplaceOpening.position.set(0, 1, -8.8);
        scene.add(fireplaceOpening);


        // Floor Lamp
        const lampGroup = new THREE.Group();
        const lampBaseGeo = new THREE.CylinderGeometry(0.8, 0.8, 0.2, 32);
        const lampBase = new THREE.Mesh(lampBaseGeo, tableFrameMaterial);
        lampBase.position.y = 0.1;
        lampGroup.add(lampBase);

        // Lamp Arm using a curve
        const curve = new THREE.CatmullRomCurve3([
            new THREE.Vector3(0, 0, 0),
            new THREE.Vector3(0, 4, 0),
            new THREE.Vector3(2, 6, 2),
            new THREE.Vector3(4, 6.5, 2)
        ]);
        const armGeo = new THREE.TubeGeometry(curve, 20, 0.1, 8, false);
        const arm = new THREE.Mesh(armGeo, tableFrameMaterial);
        lampGroup.add(arm);

        // Lampshade
        const lampshadeGeo = new THREE.CylinderGeometry(1, 1.5, 1.2, 32, 1, true);
        const lampshade = new THREE.Mesh(lampshadeGeo, lampshadeMaterial);
        lampshade.position.set(4, 6.5, 2);
        lampGroup.add(lampshade);

        lampGroup.position.set(5.5, 0, 0);
        scene.add(lampGroup);

        // --- ANIMATION LOOP ---
        function animate() {
            requestAnimationFrame(animate);

            // Update controls for smooth movement
            controls.update();

            // Fireplace flicker effect
            const time = Date.now() * 0.002;
            fireplaceLight.intensity = 1.0 + Math.sin(time * 5) * 0.2 + Math.sin(time * 13) * 0.3;
            fireplaceLight.position.y = 1.5 + Math.sin(time * 3) * 0.1;

            // Render the scene from the perspective of the camera
            renderer.render(scene, camera);
        }

        // --- RESIZE HANDLER ---
        window.addEventListener('resize', () => {
            // Update camera aspect ratio
            camera.aspect = window.innerWidth / window.innerHeight;
            camera.updateProjectionMatrix();

            // Update renderer size
            renderer.setSize(window.innerWidth, window.innerHeight);
        });

        // Start the animation
        animate();

    </script>
</body>
</html>
"""

# Load env
load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise ValueError("Missing GOOGLE_API_KEY in .env")

memory_db = SqliteMemoryDb(table_name="memories", db_file="memory.db")
memory = Memory(db=memory_db)

def extract_room_specs(raw_prompt: str, user_id: str) -> dict:
    agent = Agent(
        model=Gemini(id="gemini-2.0-flash", vertexai=False, api_key=api_key),
        tools=[ReasoningTools(add_instructions=True)],
        memory=memory,
        instructions=(
            "Extract width, length, height (in feet) and style from the user description. "
            'When missing, use default width=18, length=22, height=9, style="living room". Respond with JSON only.'
        ),
        markdown=False
    )
    resp = agent.run(raw_prompt, user_id=user_id)
    try:
        return json.loads(resp.content)
    except (json.JSONDecodeError, AttributeError):
        return {}

def find_missing(spec):
    return [k for k in REQUIRED_FIELDS if k not in spec or spec[k] in [None, ""]]

def ask_missing(missing):
    prompts = {
        "width": "Width of room in ft?",
        "length": "Length of room in ft?",
        "height": "Height of room in ft? (ENTER for default)",
        "style": "Room style/type (living room, bedroom, etc)?"
    }
    return " ".join(prompts[k] for k in missing)

def gather_spec(initial_prompt, user_id):
    spec = extract_room_specs(initial_prompt, user_id)
    # Always fill in defaults where missing/empty
    for key in DEFAULTS:
        if key not in spec or not spec[key]:
            spec[key] = DEFAULTS[key]
    # No more prompting or exception! Always fill from DEFAULTS
    return spec

def build_html_prompt(spec):
    return (
        f"You are a professional 3D room designer. "
        f"Below is an example of the HTML output I want for a room. "
        f"Please use this structure and code style to generate a similar, realistic HTML for a "
        f"{spec['width']}×{spec['length']}×{spec['height']} ft {spec['style']} room. "
        "Include sectional sofa, coffee table, media console, rug, potted plants, curtains, "
        "ambient and accent lighting, and orbit controls. Ensure HTML is self-contained and "
        "works in an iframe. Use Three.js from CDN."
        "\n\n"
        "-----\n"
        f"{REFERENCE_HTML_EXAMPLE}\n"
        "-----\n"
        "Now, generate a new HTML scene for this user's specs only (not a copy), "
        "matching the structure and best practices of the above example."
    )

def generate_room_html(spec, user_id):
    agent = Agent(
        model=Gemini(id="gemini-2.0-flash", vertexai=False, api_key=api_key),
        tools=[ReasoningTools(add_instructions=True)],
        memory=memory,
        instructions=(
            "You are a 3D designer. Given JSON room specs, output an HTML document with "
            "Three.js code that fully renders the furnished scene inside an iframe. "
            "ALWAYS use the code structure, imports, and techniques shown in the example HTML provided in the prompt."
        ),
        markdown=False
    )
    prompt = build_html_prompt(spec)
    resp = agent.run(prompt, user_id=user_id)
    return resp.content

def main():
    user_id = "user123"
    user_text = input("Describe your room (style, dimensions, etc):\n> ")
    spec = gather_spec(user_text, user_id)
    print("Room spec:", json.dumps(spec, indent=2))

    html = generate_room_html(spec, user_id)
    print("\n--- GENERATED HTML ---\n")
    print(html)

if __name__ == "__main__":
    main()
