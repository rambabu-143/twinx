import json
import os
import requests
from dotenv import load_dotenv

from agno.agent import Agent
from agno.models.google import Gemini
from agno.tools.reasoning import ReasoningTools
from agno.memory.v2.memory import Memory
from agno.memory.v2.db.sqlite import SqliteMemoryDb

# --- CONFIGURABLE DEFAULTS (Luxury Style) ---
REQUIRED_FIELDS = ["width", "length", "height", "style"]
DEFAULTS = {
    "width": 22.0,
    "length": 28.0,
    "height": 10.0,
    "style": "luxury living room"
}

REFERENCE_HTML_EXAMPLE = """
<!-- Example: Realistic, luxury 3D room with ray-traced lighting and detailed objects. -->
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Luxury 3D Living Room Simulation</title>
    <style>
        body { margin: 0; background: #181b23; }
        canvas { display: block; }
        .info {
            position: absolute; top: 10px; left: 10px; color: #fff; background: rgba(30,30,30,0.7);
            padding: 12px 20px; border-radius: 10px; font-size: 15px; font-family: 'Inter', sans-serif; letter-spacing: 0.01em;
        }
    </style>
</head>
<body>
    <div class="info">
        <b>Controls:</b><br>
        - <b>Rotate:</b> Drag mouse<br>
        - <b>Zoom:</b> Scroll<br>
        - <b>Pan:</b> Right-click + drag
    </div>
    <script async src="https://unpkg.com/es-module-shims@1.8.3/dist/es-module-shims.js"></script>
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
    import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

    // Renderer setup (enable physically correct lighting & shadows)
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.physicallyCorrectLights = true;
    document.body.appendChild(renderer.domElement);

    // Scene with RoomEnvironment for realistic indirect lighting
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x181b23);
    scene.environment = new RoomEnvironment(renderer);

    // Camera
    const camera = new THREE.PerspectiveCamera(70, window.innerWidth / window.innerHeight, 0.1, 100);
    camera.position.set(16, 12, 25);

    // Controls
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.1;
    controls.target.set(0, 4, 0);

    // Floor (reflective marble)
    const floorGeo = new THREE.PlaneGeometry(40, 40);
    const floorMat = new THREE.MeshPhysicalMaterial({
        color: 0xf5f0ea, roughness: 0.15, metalness: 0.25, reflectivity: 0.45, clearcoat: 1, clearcoatRoughness: 0.1
    });
    const floor = new THREE.Mesh(floorGeo, floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);

    // Luxury Walls
    const wallMat = new THREE.MeshPhysicalMaterial({
        color: 0xf2edea, roughness: 0.7, metalness: 0.05, sheen: 0.5, sheenColor: 0xf8f4ef
    });
    function createWall(w, h, d, x, y, z, ry=0) {
        const geo = new THREE.BoxGeometry(w, h, d);
        const mesh = new THREE.Mesh(geo, wallMat);
        mesh.position.set(x, y, z);
        mesh.rotation.y = ry;
        mesh.castShadow = true; mesh.receiveShadow = true;
        scene.add(mesh);
    }
    createWall(40, 10, 0.5, 0, 5, -20); // Back
    createWall(40, 10, 0.5, 0, 5, 20);  // Front
    createWall(0.5, 10, 40, -20, 5, 0); // Left
    createWall(0.5, 10, 40, 20, 5, 0);  // Right

    // Window wall (panoramic window)
    const glassMat = new THREE.MeshPhysicalMaterial({
        color: 0xcfe8f7, roughness: 0.05, transmission: 1.0, opacity: 0.75, transparent: true, ior: 1.5, thickness: 0.15
    });
    const windowGeo = new THREE.BoxGeometry(16, 7, 0.15);
    const windowMesh = new THREE.Mesh(windowGeo, glassMat);
    windowMesh.position.set(0, 5, 20.3);
    scene.add(windowMesh);

    // Lighting: physically accurate area lights and spotlights for realism
    const ambient = new THREE.AmbientLight(0xffffff, 0.55);
    scene.add(ambient);

    const sunLight = new THREE.DirectionalLight(0xf4eedc, 1.4);
    sunLight.position.set(10, 18, 8);
    sunLight.castShadow = true;
    sunLight.shadow.camera.top = 20;
    sunLight.shadow.camera.bottom = -20;
    sunLight.shadow.camera.left = -20;
    sunLight.shadow.camera.right = 20;
    sunLight.shadow.mapSize.width = 2048;
    sunLight.shadow.mapSize.height = 2048;
    scene.add(sunLight);

    // Recessed ceiling area lights
    function createCeilingLight(x, z) {
        const light = new THREE.RectAreaLight(0xfff2cd, 6, 4, 2);
        light.position.set(x, 9.7, z);
        light.rotation.x = -Math.PI/2;
        scene.add(light);
    }
    createCeilingLight(-7, -7); createCeilingLight(7, 7); createCeilingLight(-7, 7); createCeilingLight(7, -7);

    // Plush Sectional Sofa (luxury, white leather, gold trim)
    function createSofa() {
        const sofaGroup = new THREE.Group();
        const seatMat = new THREE.MeshPhysicalMaterial({ color: 0xfdf7f1, roughness: 0.18, metalness: 0.5, sheen: 1, sheenColor: 0xffffff });
        const trimMat = new THREE.MeshPhysicalMaterial({ color: 0xd4b16a, metalness: 1, roughness: 0.1 });
        // Seat base
        const baseGeo = new THREE.BoxGeometry(8, 2, 3.5);
        const base = new THREE.Mesh(baseGeo, seatMat);
        base.position.set(0, 1, 2.5);
        base.castShadow = true; base.receiveShadow = true;
        sofaGroup.add(base);
        // Trim
        const trimGeo = new THREE.BoxGeometry(8.2, 0.15, 3.7);
        const trim = new THREE.Mesh(trimGeo, trimMat);
        trim.position.set(0, 0.2, 2.5);
        trim.castShadow = true;
        sofaGroup.add(trim);
        // Cushions (more detailed)
        for(let i=-2.5;i<=2.5;i+=2.5){
            const cushionGeo = new THREE.BoxGeometry(2.6,1,3.1);
            const cushion = new THREE.Mesh(cushionGeo, seatMat);
            cushion.position.set(i,2,2.5);
            cushion.castShadow=true;
            sofaGroup.add(cushion);
        }
        // Chaise
        const chaiseGeo = new THREE.BoxGeometry(3, 2, 6);
        const chaise = new THREE.Mesh(chaiseGeo, seatMat);
        chaise.position.set(-5.6, 1, 0);
        chaise.castShadow=true;
        sofaGroup.add(chaise);
        // Pillows (detail)
        for(let i=0;i<3;i++){
            const pillowGeo = new THREE.BoxGeometry(1,0.7,0.5);
            const pillow = new THREE.Mesh(pillowGeo, seatMat);
            pillow.position.set(-2.5+i*2.5,2.8,2.5);
            pillow.castShadow=true;
            sofaGroup.add(pillow);
        }
        sofaGroup.position.x = 4;
        scene.add(sofaGroup);
    }
    createSofa();

    // Designer Coffee Table (round, gold+glass)
    const coffeeGeo = new THREE.CylinderGeometry(2, 2, 0.25, 40);
    const coffeeMat = new THREE.MeshPhysicalMaterial({ color: 0xf2e5b7, metalness: 1, roughness: 0.2 });
    const coffeeTable = new THREE.Mesh(coffeeGeo, coffeeMat);
    coffeeTable.position.set(0, 0.4, 1);
    coffeeTable.castShadow = true; coffeeTable.receiveShadow = true;
    scene.add(coffeeTable);
    const glassTopGeo = new THREE.CylinderGeometry(2.1, 2.1, 0.1, 40);
    const glassTopMat = new THREE.MeshPhysicalMaterial({
        color: 0xffffff, roughness: 0.03, transmission: 1.0, transparent: true, opacity: 0.7, ior: 1.5, thickness: 0.12
    });
    const glassTop = new THREE.Mesh(glassTopGeo, glassTopMat);
    glassTop.position.set(0, 0.53, 1);
    scene.add(glassTop);

    // Potted Plant (tall palm)
    const plantMat = new THREE.MeshPhysicalMaterial({ color: 0x92c47a, roughness: 0.8 });
    const potGeo = new THREE.CylinderGeometry(0.7, 1, 1.4, 20);
    const potMat = new THREE.MeshPhysicalMaterial({ color: 0x8c6842, roughness: 0.5 });
    const pot = new THREE.Mesh(potGeo, potMat);
    pot.position.set(-6,0.7,6.5);
    scene.add(pot);
    for(let i=0;i<12;i++){
        const leafGeo = new THREE.BoxGeometry(0.2, 1.2, 0.05);
        const leaf = new THREE.Mesh(leafGeo, plantMat);
        leaf.position.set(-6,2,6.5);
        leaf.rotation.z = Math.PI*2*i/12;
        leaf.castShadow=true;
        scene.add(leaf);
    }

    // Rug (luxury Persian style)
    const rugGeo = new THREE.CircleGeometry(5, 50);
    const rugMat = new THREE.MeshPhysicalMaterial({
        color: 0xeccf99, roughness: 0.7, metalness: 0.15
    });
    const rug = new THREE.Mesh(rugGeo, rugMat);
    rug.position.set(0,0.02,1);
    rug.rotation.x = -Math.PI/2;
    rug.receiveShadow = true;
    scene.add(rug);

    // Animation loop
    function animate() {
        requestAnimationFrame(animate);
        controls.update();
        renderer.render(scene, camera);
    }
    window.addEventListener('resize', () => {
        camera.aspect = window.innerWidth/window.innerHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(window.innerWidth, window.innerHeight);
    });
    animate();
    </script>
</body>
</html>
"""

# --- LOAD API KEY ---
load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise ValueError("Missing GOOGLE_API_KEY in .env")

memory_db = SqliteMemoryDb(table_name="memories", db_file="memory.db")
memory = Memory(db=memory_db)

# --- PROMPT ENHANCER AGENT ---
def extract_room_specs(raw_prompt: str, user_id: str) -> dict:
    agent = Agent(
        model=Gemini(id="gemini-2.0-flash", vertexai=False, api_key=api_key),
        tools=[ReasoningTools(add_instructions=True)],
        memory=memory,
        instructions=(
            "You are a prompt-enhancing interior designer assistant. "
            "Given a user description of a room, extract and enhance all missing details. "
            "Your output should be strict JSON with these fields: width (float, ft), length (float, ft), "
            "height (float, ft), style (string, e.g., 'luxury living room', 'modern bedroom'). "
            "For any missing or unclear fields, use luxury defaults: width=22, length=28, height=10, style='luxury living room'."
        ),
        markdown=False
    )
    resp = agent.run(raw_prompt, user_id=user_id)
    try:
        return json.loads(resp.content)
    except (json.JSONDecodeError, AttributeError):
        return {}

def gather_spec(initial_prompt, user_id):
    spec = extract_room_specs(initial_prompt, user_id)
    for key in DEFAULTS:
        if key not in spec or not spec[key]:
            spec[key] = DEFAULTS[key]
    return spec

# --- IMAGE GENERATION AGENT (GEMINI, LUXURY FOCUS) ---
def generate_images_from_spec(spec, user_id):
    img_agent = Agent(
        model=Gemini(id="gemini-2.0-flash", vertexai=False, api_key=api_key),
        tools=[ReasoningTools(add_instructions=True)],
        memory=memory,
        instructions=(
            "You are a luxury interior rendering artist. "
            "Given a room specification, generate FOUR photorealistic images as if seen from the center of each wall, "
            "facing inward: (1) front, (2) left, (3) right, (4) back. "
            "The room should be a high-end, luxury space with: large plush sofas (white, leather, gold trim), glass+gold coffee table, Persian rug, palm plant, "
            "designer lighting, panoramic windows, marble floors, and elegant color schemes. Use realistic, soft shadows and strong sunlight where appropriate. "
            "Every detail should be clear: wall decor, cushions, trim, material, floor texture, and all lights on. "
            "Return a JSON array of four public image URLs."
        ),
        markdown=False
    )
    prompt = (
        f"Room details:\n"
        f"- Size: {spec['width']}x{spec['length']}x{spec['height']} ft\n"
        f"- Style: {spec['style']} (make it ultra-luxury)\n"
        f"- Furniture: plush white/gold leather sectional sofa, designer coffee table, Persian rug, potted palm, large windows, advanced lighting\n"
        f"- Lighting: luxury ceiling/area/spotlights with soft raytraced shadows and sunbeams\n"
        f"Please render four side views of this luxury room, as if taken with a wide-angle camera. All details must be sharp and realistic."
    )
    resp = img_agent.run(prompt, user_id=user_id)
    try:
        images = json.loads(resp.content)
        if isinstance(images, list) and len(images) == 4:
            return images
        urls = [line for line in resp.content.split() if line.startswith("http")]
        return urls[:4]
    except Exception:
        print("[WARNING] Could not parse images from Gemini response.")
        return [
            "image_front.png",
            "image_left.png",
            "image_right.png",
            "image_back.png",
        ]

def download_images(image_urls, output_folder="luxury_room_images"):
    os.makedirs(output_folder, exist_ok=True)
    local_paths = []
    for idx, url in enumerate(image_urls):
        try:
            resp = requests.get(url, timeout=30)
            ext = "png" if "png" in resp.headers.get("content-type", "") else "jpg"
            filename = f"{output_folder}/luxury_room_view_{idx+1}.{ext}"
            with open(filename, "wb") as f:
                f.write(resp.content)
            local_paths.append(filename)
            print(f"[INFO] Saved {url} as {filename}")
        except Exception as e:
            print(f"[ERROR] Could not download {url}: {e}")
    return local_paths

def build_html_prompt_with_images(spec, image_urls):
    images_block = "\n".join([f"Side view {i+1}: {url}" for i, url in enumerate(image_urls)])
    return (
        "You are a world-class 3D architect. "
        "Given a luxury interior room specification and four reference images (front, left, right, back), "
        "generate a complete HTML file with Three.js code. "
        "Requirements:\n"
        "- The 3D scene MUST match the luxury details, color, and layout of the reference images.\n"
        "- Use physically based (PBR) materials, ray-traced lighting (simulate using Three.js), and enable realistic soft shadows throughout.\n"
        "- Place plush, detailed furniture (sofa, coffee table, Persian rug, palm plant, decor) as shown in the images.\n"
        "- Lighting must look natural, with clear daylight and soft area lights.\n"
        "- Walls, floors, windows, and objects must have correct scale, rich textures, and visible details (cushions, trim, pillows, plant leaves, etc).\n"
        "- Scene must be visually impressive: like a luxury real estate advertisement, not a basic demo!\n"
        "- Use the provided code example as a template for luxury and lighting realism.\n"
        "- Output only a single, complete HTML file."
        f"\n\nReference images:\n{images_block}\n"
        f"\nEXAMPLE HTML:\n-----\n{REFERENCE_HTML_EXAMPLE}\n-----"
    )

def generate_room_html_with_images(spec, image_urls, user_id):
    agent = Agent(
        model=Gemini(id="gemini-2.0-flash", vertexai=False, api_key=api_key),
        tools=[ReasoningTools(add_instructions=True)],
        memory=memory,
        instructions=(
            "You are a luxury 3D architect. Given a luxury room spec and four reference images, "
            "generate a complete HTML+Three.js file that visually matches the images. "
            "The scene MUST feature raytraced lighting, soft realistic shadows, physically based materials, and detailed luxury furniture. "
            "Follow the reference images and provided code for realism and quality."
        ),
        markdown=False
    )
    prompt = build_html_prompt_with_images(spec, image_urls)
    resp = agent.run(prompt, user_id=user_id)
    return resp.content

def main():
    user_id = "user123"
    user_text = input("Describe your dream luxury room (style, features, etc):\n> ")

    # Step 1: Prompt Enhancer Agent
    spec = gather_spec(user_text, user_id)
    print("Room spec:", json.dumps(spec, indent=2))

    # Step 2: Image Generation Agent
    image_urls = generate_images_from_spec(spec, user_id)
    print("Generated image references:", image_urls)
    local_files = download_images(image_urls)
    print("Images downloaded locally:", local_files)

    # Step 3: 3D HTML Generation Agent
    html = generate_room_html_with_images(spec, image_urls, user_id)
    print("\n--- GENERATED HTML ---\n")
    print(html)

if __name__ == "__main__":
    main()
