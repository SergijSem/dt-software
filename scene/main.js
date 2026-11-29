import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { loadStation } from './station.js';
import './styles.css';

// Контейнер сцени
const container = document.getElementById('scene-container');
const status = document.getElementById('status');

// Сцена
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xE8EDF2);

// Підлога
const floorGeometry = new THREE.PlaneGeometry(100, 100);

const floorMaterial = new THREE.MeshStandardMaterial({
    color: 0xF5F6F8,
    roughness: 0.9,
    metalness: 0
});

const floor = new THREE.Mesh(floorGeometry, floorMaterial);
floor.rotation.x = -Math.PI / 2;
floor.position.y = -0.02;
floor.receiveShadow = true;
scene.add(floor);

// Координатна сітка
const grid = new THREE.GridHelper(
    100,
    100,
    0xAAB7C4,
    0xD5DCE4
);
grid.position.y = 0;
scene.add(grid);

// Камера
const camera = new THREE.PerspectiveCamera(
    45,
    window.innerWidth / window.innerHeight,
    0.1,
    1000
);

camera.position.set(5, 4, 7);

// Рендерер
const renderer = new THREE.WebGLRenderer({
    antialias: true
});

renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;

container.appendChild(renderer.domElement);

// Загальне освітлення
const ambientLight = new THREE.HemisphereLight(
    0xffffff,
    0x505568,
    2
);
scene.add(ambientLight);

// Основне спрямоване освітлення
const directionalLight = new THREE.DirectionalLight(0xffffff, 3);
directionalLight.position.set(5, 10, 7);
directionalLight.castShadow = true;

directionalLight.shadow.mapSize.set(2048, 2048);
directionalLight.shadow.camera.near = 0.5;
directionalLight.shadow.camera.far = 50;
directionalLight.shadow.camera.left = -15;
directionalLight.shadow.camera.right = 15;
directionalLight.shadow.camera.top = 15;
directionalLight.shadow.camera.bottom = -15;

scene.add(directionalLight);

// Додаткове заповнювальне освітлення
const fillLight = new THREE.DirectionalLight(0x9bbcff, 1);
fillLight.position.set(-6, 4, -5);
scene.add(fillLight);

// Керування камерою
const controls = new OrbitControls(camera, renderer.domElement);

controls.enableDamping = true;
controls.dampingFactor = 0.05;
controls.enableZoom = true;
controls.enablePan = true;

// Завантаження моделей і створення LOD
let scooterLOD = null;

// Вибір елементів 3D-моделі
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();

let selectedElement = null;
let selectionHelper = null;

// Цільові положення камери для плавного переміщення
let cameraDestination = null;
let targetDestination = null;

try {
    const model = await loadStation(scene);
    scooterLOD = model.lod;

    const center = new THREE.Vector3(0, model.size.y / 2, 0);
    const distance = model.maxSize * 2;

    controls.target.copy(center);

    camera.position.set(
        distance,
        model.maxSize * 0.6 + center.y,
        distance
    );

    camera.near = Math.max(model.maxSize / 1000, 0.01);
    camera.far = model.maxSize * 200;
    camera.updateProjectionMatrix();

    controls.update();

    status.textContent = 'Електроскутер завантажено';
} catch (error) {
    console.error('Помилка завантаження моделі:', error);
    status.textContent = 'Помилка завантаження моделі';
}

// Початкове положення камери для повернення до огляду всього скутера
const overviewPosition = camera.position.clone();
const overviewTarget = controls.target.clone();


// Елементи, які дозволено вибирати
const focusableElements = new Set([
    'battery',
    'motor',
    'runningGear',
    'handlebar',
    'frontWheel'
]);

function findElement(object) {
    while (object && object.userData.element === undefined) {
        object = object.parent;
    }

    return object?.userData.element !== undefined
        ? object
        : null;
}

// Прибирання попереднього виділення
function clearSelection() {
    selectedElement = null;

    if (selectionHelper) {
        scene.remove(selectionHelper);
        selectionHelper.geometry.dispose();
        selectionHelper.material.dispose();
        selectionHelper = null;
    }
}

// Повернення до загального огляду
function resetCamera() {
    clearSelection();

    cameraDestination = overviewPosition.clone();
    targetDestination = overviewTarget.clone();
}

// Кнопка верхньої панелі
document.getElementById('reset-camera')
    .addEventListener('click', resetCamera);

// Вибір елемента моделі
function selectElement(event) {
    if (!scooterLOD) return;

    const rect = renderer.domElement.getBoundingClientRect();

    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

    raycaster.setFromCamera(pointer, camera);

    const intersections = raycaster.intersectObject(scooterLOD, true);

    // Шукаємо перший доступний елемент, пропускаючи body
    let element = null;

    for (const intersection of intersections) {
        const candidate = findElement(intersection.object);

        if (
            candidate &&
            focusableElements.has(candidate.userData.element)
        ) {
            element = candidate;
            break;
        }
    }

    if (!element) return;

    selectedElement = element;

    // Прибираємо попереднє виділення
    if (selectionHelper) {
        scene.remove(selectionHelper);
        selectionHelper.geometry.dispose();
        selectionHelper.material.dispose();
        selectionHelper = null;
    }

    // Виділяємо вибраний вузол рамкою
    const bounds = new THREE.Box3().setFromObject(selectedElement);

    selectionHelper = new THREE.Box3Helper(bounds, 0x1976d2);
    scene.add(selectionHelper);

    // Центр і розмір компонента
    const sphere = bounds.getBoundingSphere(new THREE.Sphere());

    const direction = camera.position
        .clone()
        .sub(controls.target)
        .normalize();

    const distance = Math.max(sphere.radius * 3, 1.2);

    targetDestination = sphere.center.clone();

    cameraDestination = sphere.center
        .clone()
        .add(direction.multiplyScalar(distance));

    console.log('Вибраний елемент:', selectedElement.userData.element);
}

renderer.domElement.addEventListener('click', selectElement);

// Подвійне натискання на порожнє місце повертає загальний огляд
renderer.domElement.addEventListener('dblclick', (event) => {
    if (!scooterLOD) return;

    const rect = renderer.domElement.getBoundingClientRect();

    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

    raycaster.setFromCamera(pointer, camera);

    const intersections = raycaster.intersectObject(scooterLOD, true);

    if (intersections.length > 0) return;

    selectedElement = null;

    if (selectionHelper) {
        scene.remove(selectionHelper);
        selectionHelper.geometry.dispose();
        selectionHelper.material.dispose();
        selectionHelper = null;
    }

    cameraDestination = overviewPosition.clone();
    targetDestination = overviewTarget.clone();
});

// Зміна розміру вікна
window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();

    renderer.setSize(window.innerWidth, window.innerHeight);
});

// Цикл рендерингу
function animate() {
    requestAnimationFrame(animate);

    // Плавне переміщення камери до вибраного елемента
    if (cameraDestination && targetDestination) {
        camera.position.lerp(cameraDestination, 0.08);
        controls.target.lerp(targetDestination, 0.08);

        if (
            camera.position.distanceTo(cameraDestination) < 0.01 &&
            controls.target.distanceTo(targetDestination) < 0.01
        ) {
            camera.position.copy(cameraDestination);
            controls.target.copy(targetDestination);

            cameraDestination = null;
            targetDestination = null;
        }
    }

    controls.update();

    if (scooterLOD) {
        camera.updateMatrixWorld();
        scooterLOD.update(camera);
    }

    renderer.render(scene, camera);
}

animate();