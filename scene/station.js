import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);

function prepareShadows(model) {
    model.traverse((object) => {
        if (object.isMesh) {
            object.castShadow = true;
            object.receiveShadow = true;
        }
    });
}

function createProxy(size) {
    const geometry = new THREE.BoxGeometry(size.x, size.y, size.z);
    const material = new THREE.MeshStandardMaterial({
        color: 0x8a929b,
        roughness: 0.85,
        metalness: 0.05
    });

    const proxy = new THREE.Mesh(geometry, material);
    proxy.castShadow = true;
    proxy.receiveShadow = true;

    return proxy;
}

export async function loadStation(scene) {
    const [detailedGLTF, simplifiedGLTF] = await Promise.all([
        loader.loadAsync('./models/scooter-meshopt.glb'),
        loader.loadAsync('./models/scooter-lod1-meshopt.glb')
    ]);

    const detailed = detailedGLTF.scene;
    const simplified = simplifiedGLTF.scene;

    // Індекс вузлів моделі за ідентифікатором extras.element.
    const elements = new Map();

    for (const model of [detailed, simplified]) {
        model.traverse((object) => {
            const element = object.userData.element;

            if (element !== undefined) {
                if (!elements.has(element)) {
                    elements.set(element, []);
                }

                elements.get(element).push(object);
            }
        });
    }

    console.log(
        'Знайдені вузли моделі:',
        [...elements.keys()]
    );

    prepareShadows(detailed);
    prepareShadows(simplified);

    // Визначаємо габарити детальної моделі.
    const bounds = new THREE.Box3().setFromObject(detailed);
    const center = bounds.getCenter(new THREE.Vector3());
    const size = bounds.getSize(new THREE.Vector3());

    // Центруємо скутер і встановлюємо його на рівень підлоги.
    const lod = new THREE.LOD();

    lod.position.set(
        -center.x,
        -bounds.min.y-0.12,
        -center.z
    );

    lod.addLevel(detailed, 0);
    lod.addLevel(simplified, 15, 0.1);
    lod.addLevel(createProxy(size), 60, 0.1);
    lod.addLevel(new THREE.Object3D(), 250, 0.1);

    scene.add(lod);

    console.log('3D-модель електроскутера завантажена');
    console.log('Габарити моделі:', size);

    return {
        lod,
        size,
        elements,
        maxSize: Math.max(size.x, size.y, size.z)
    };
}
