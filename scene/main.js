import * as THREE from 'three';
import Chart from 'chart.js/auto';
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
    container.clientWidth / container.clientHeight,
    0.1,
    1000
);

camera.position.set(5, 4, 7);

// Рендерер
const renderer = new THREE.WebGLRenderer({
    antialias: true
});

renderer.setSize(
    container.clientWidth,
    container.clientHeight
);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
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

// Індекс вузлів 3D-моделі.
let scooterElements = new Map();

// Дані логічних компонентів, для яких немає окремої геометрії.
const logicalTelemetry = {};

// Поточні стани компонентів цифрового двійника.
const elementStates = {
    battery: 'unknown',
    motor: 'unknown',
    runningGear: 'unknown'
};

// Кольори станів.
const stateColors = {
    normal: 0x269b58,
    warning: 0xe5a000,
    critical: 0xd94343
};

// Звукові сповіщення про зміну стану цифрового двійника.
let audioContext = null;
let audioEnabled = false;
let previousOverallState = 'unknown';

const soundButton = document.getElementById('toggle-sound');

// Вмикання та вимикання звуку користувачем.
soundButton.addEventListener('click', async () => {
    if (!audioContext) {
        audioContext = new (
            window.AudioContext || window.webkitAudioContext
        )();
    }

    if (!audioEnabled) {
        await audioContext.resume();

        audioEnabled = true;
        soundButton.textContent = 'Вимкнути звук';
        soundButton.classList.add('sound-enabled');

        console.log('[AUDIO] Звукові сповіщення увімкнено.');
    } else {
        audioEnabled = false;
        soundButton.textContent = 'Увімкнути звук';
        soundButton.classList.remove('sound-enabled');

        console.log('[AUDIO] Звукові сповіщення вимкнено.');
    }
});

// Генерація одного звукового сигналу.
function playTone(frequency, startTime, duration) {
    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();

    oscillator.type = 'sine';
    oscillator.frequency.setValueAtTime(
        frequency,
        startTime
    );

    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.exponentialRampToValueAtTime(
        0.15,
        startTime + 0.02
    );
    gain.gain.exponentialRampToValueAtTime(
        0.0001,
        startTime + duration
    );

    oscillator.connect(gain);
    gain.connect(audioContext.destination);

    oscillator.start(startTime);
    oscillator.stop(startTime + duration);
}

// Звукове сповіщення відповідно до рівня небезпеки.
function playAlertSound(state) {
    if (!audioEnabled || !audioContext) return;

    const now = audioContext.currentTime;

    if (state === 'warning') {
        // Один короткий сигнал попередження.
        playTone(880, now, 0.18);
    }

    if (state === 'critical') {
        // Два сигнали аварійного стану.
        playTone(660, now, 0.20);
        playTone(440, now + 0.25, 0.25);
    }
}

// Визначення загального стану за станами компонентів.
function checkStateTransition() {
    const states = Object.values(elementStates);

    let currentOverallState = 'normal';

    if (states.includes('critical')) {
        currentOverallState = 'critical';
    } else if (states.includes('warning')) {
        currentOverallState = 'warning';
    } else if (states.every(state => state === 'unknown')) {
        currentOverallState = 'unknown';
    }

    // Сповіщення лише при переході в новий стан.
    if (
        currentOverallState !== previousOverallState &&
        (
            currentOverallState === 'warning' ||
            currentOverallState === 'critical'
        )
    ) {
        playAlertSound(currentOverallState);

        console.log(
            '[AUDIO] Перехід у стан:',
            currentOverallState
        );
    }

    previousOverallState = currentOverallState;
}

// Порогові значення струму батареї.
const CURRENT_WARNING_A = 30;
const CURRENT_CRITICAL_A = 40;

// Анімація коліс і підрахунок кадрів.
const wheelClock = new THREE.Clock();
let currentSpeedKmh = 0;
let renderedFrames = 0;

// Збереження початкових матеріалів та їхніх кольорів.
function prepareElementMaterials() {
    for (const nodes of scooterElements.values()) {
        for (const root of nodes) {
            root.traverse((object) => {
                if (!object.isMesh || object.userData.dtMaterialsPrepared) {
                    return;
                }

                const originalMaterials = Array.isArray(object.material)
                    ? object.material
                    : [object.material];

                object.userData.dtOriginalColors = originalMaterials.map(
                    material => material.color?.clone() ?? null
                );

                object.userData.dtOriginalEmissive = originalMaterials.map(
                    material => material.emissive?.clone() ?? null
                );

                object.userData.dtOriginalEmissiveIntensity = originalMaterials.map(
                    material => material.emissiveIntensity ?? 0
                );

                object.material = Array.isArray(object.material)
                    ? object.material.map(material => material.clone())
                    : object.material.clone();

                object.userData.dtMaterialsPrepared = true;
            });
        }
    }
}

// Зміна кольору геометричного компонента.
function setElementState(element, state) {
    const nodes = scooterElements.get(element) ?? [];

    elementStates[element] = state;

    for (const root of nodes) {
        root.traverse((object) => {
            if (!object.isMesh || !object.userData.dtMaterialsPrepared) {
                return;
            }

            const materials = Array.isArray(object.material)
                ? object.material
                : [object.material];

            materials.forEach((material, index) => {
                if (state === 'unknown') {
                    const originalColor =
                        object.userData.dtOriginalColors[index];

                    const originalEmissive =
                        object.userData.dtOriginalEmissive[index];

                    if (originalColor && material.color) {
                        material.color.copy(originalColor);
                    }

                    if (originalEmissive && material.emissive) {
                        material.emissive.copy(originalEmissive);
                    }

                    material.emissiveIntensity =
                        object.userData.dtOriginalEmissiveIntensity[index];

                    return;
                }

                const color = stateColors[state];

                if (color === undefined) return;

                if (material.color) {
                    material.color.setHex(color);
                }

                // Додаткове підсвічування для помітності стану.
                if (material.emissive) {
                    material.emissive.setHex(color);
                    material.emissiveIntensity = 0.35;
                }
            });
        });
    }
}

// Визначення стану батареї за зарядом і струмом.
function getBatteryState(chargeSample, currentSample) {
    if (
        !chargeSample || chargeSample.value == null ||
        !currentSample || currentSample.value == null
    ) {
        return 'unknown';
    }

    const charge = Number(chargeSample.value);
    const current = Math.abs(Number(currentSample.value));

    if (
        !Number.isFinite(charge) ||
        !Number.isFinite(current)
    ) {
        return 'unknown';
    }

    // Критичний стан за зарядом або струмом.
    if (
        charge < 20 ||
        current >= CURRENT_CRITICAL_A
    ) {
        return 'critical';
    }

    // Попередження за зарядом або струмом.
    if (
        charge < 60 ||
        current >= CURRENT_WARNING_A
    ) {
        return 'warning';
    }

    return 'normal';
}

// Визначення стану двигуна за температурою.
// Не використовуємо age_seconds або valid.
function getMotorState(sample) {
    if (!sample || sample.value == null) {
        return 'unknown';
    }

    const value = Number(sample.value);

    if (!Number.isFinite(value)) {
        return 'unknown';
    }

    if (value > 90) return 'critical';
    if (value >= 70) return 'warning';

    return 'normal';
}

// Визначення стану ходової частини за швидкістю.
function getRunningGearState(sample) {
    if (!sample || sample.value == null) {
        return 'unknown';
    }

    const value = Number(sample.value);

    if (!Number.isFinite(value)) {
        return 'unknown';
    }

    if (value > 50) return 'critical';
    if (value >= 45) return 'warning';

    return 'normal';
}

// Оновлення кольорів за отриманою телеметрією.
function updateVisualStates(telemetry, writeLog = true) {
    const batteryCharge = telemetry.SIG_SOC_06;
    const batteryCurrent = telemetry.SIG_CUR_03;
    const motorSample = telemetry.SIG_TMP_05;
    const speedSample = telemetry.SIG_VEL_01;

    setElementState(
        'battery',
        getBatteryState(batteryCharge, batteryCurrent)
    );

    setElementState(
        'motor',
        getMotorState(motorSample)
    );

    setElementState(
        'runningGear',
        getRunningGearState(speedSample)
    );

    if (writeLog) {
        console.log('[VISUAL] Батарея:', elementStates.battery);
        console.log('[VISUAL] Двигун:', elementStates.motor);
        console.log('[VISUAL] Ходова частина:', elementStates.runningGear);
    }

    checkStateTransition();
}

// Остання отримана телеметрія для інформаційної панелі.
let latestTelemetry = {};
let latestState = null;
let visualTestActive = false;
let performanceTestActive = false;

// Створення панелі інформації про вибраний компонент.
const componentPanel = document.createElement('div');

componentPanel.id = 'component-panel';
componentPanel.innerHTML = `
    <button id="close-component-panel">×</button>
    <h3 id="component-title">Компонент</h3>
    <div id="component-state"></div>
    <div id="component-values"></div>
    <div id="component-reason"></div>
`;

container.appendChild(componentPanel);

// Закриття панелі.
document.getElementById('close-component-panel')
    .addEventListener('click', () => {
        componentPanel.classList.remove('visible');
    });

// Формування інформації про вибраний компонент.
function updateComponentPanel() {
    if (!selectedElement) return;

    const element = selectedElement.userData.element;
    const telemetry = latestTelemetry;

    const title = document.getElementById('component-title');
    const state = document.getElementById('component-state');
    const values = document.getElementById('component-values');
    const reason = document.getElementById('component-reason');

    const definitions = {
        battery: {
            title: 'Батарея',
            signals: [
                ['Рівень заряду', 'SIG_SOC_06', '%'],
                ['Струм', 'SIG_CUR_03', 'А'],
                ['Напруга', 'SIG_VOL_04', 'В']
            ],
            state: elementStates.battery,
            explanation: {
                normal: 'Рівень заряду батареї в нормі.',
                warning: 'Рівень заряду батареї знижений.',
                critical: 'Критично низький рівень заряду батареї.',
                unknown: 'Недостатньо даних для оцінювання батареї.'
            }
        },
        motor: {
            title: 'Двигун',
            signals: [
                ['Температура', 'SIG_TMP_05', '°C'],
                ['Оберти', 'SIG_RPM_02', 'об/хв']
            ],
            state: elementStates.motor,
            explanation: {
                normal: 'Температура двигуна в нормі.',
                warning: 'Підвищена температура двигуна.',
                critical: 'Перегрів двигуна!',
                unknown: 'Недостатньо даних для оцінювання двигуна.'
            }
        },
        runningGear: {
            title: 'Заднє колесо / ходова частина',
            signals: [
                ['Швидкість', 'SIG_VEL_01', 'км/год']
            ],
            state: elementStates.runningGear,
            explanation: {
                normal: 'Швидкість у допустимому діапазоні.',
                warning: 'Швидкість наближається до граничного значення.',
                critical: 'Перевищено граничну швидкість!',
                unknown: 'Недостатньо даних для оцінювання ходової частини.'
            }
        }
    };

    const definition = definitions[element];

    if (!definition) return;

    title.textContent = definition.title;

    const stateNames = {
        normal: 'Норма',
        warning: 'Попередження',
        critical: 'Аварія',
        unknown: 'Невідомо'
    };

    state.className = `component-state state-${definition.state}`;
    state.textContent = `Стан: ${stateNames[definition.state]}`;

    values.innerHTML = '';

    for (const [name, signalId, unit] of definition.signals) {
        const sample = telemetry[signalId];

        const row = document.createElement('div');
        row.className = 'component-value-row';

        const label = document.createElement('span');
        label.textContent = name;

        const value = document.createElement('strong');

        value.textContent =
            sample && sample.value != null
                ? `${sample.value} ${unit}`
                : '—';

        row.append(label, value);
        values.appendChild(row);
    }

    reason.textContent = definition.explanation[definition.state];


    // Формування пояснень стану батареї за зарядом і струмом.
    if (element === 'battery') {
        const chargeSample = telemetry.SIG_SOC_06;
        const currentSample = telemetry.SIG_CUR_03;

        const problems = [];

        if (chargeSample && chargeSample.value != null) {
            const charge = Number(chargeSample.value);

            if (charge < 20) {
                problems.push(`Критично низький заряд батареї: ${charge}%.`);
            } else if (charge < 60) {
                problems.push(`Знижений рівень заряду батареї: ${charge}%.`);
            }
        }

        if (currentSample && currentSample.value != null) {
            const current = Math.abs(Number(currentSample.value));

            if (Number.isFinite(current)) {
                if (current >= CURRENT_CRITICAL_A) {
                    problems.push(`Критичний струм батареї: ${current} А.`);
                } else if (current >= CURRENT_WARNING_A) {
                    problems.push(`Підвищений струм батареї: ${current} А.`);
                }
            }
        }

        if (problems.length > 0) {
            reason.textContent = problems.join(' ');
        } else {
            reason.textContent = 'Заряд і струм батареї в нормі.';
        }
    }
    componentPanel.classList.add('visible');
}

// Відповідність сигналів телеметрії об'єктам і властивостям КП4.
const telemetryBindings = {
    SIG_VEL_01: {
        component: 'org.pzks:running-gear-1',
        element: 'runningGear',
        property: 'speed'
    },
    SIG_RPM_02: {
        component: 'org.pzks:motor-1',
        element: 'motor',
        property: 'rpm'
    },
    SIG_TMP_05: {
        component: 'org.pzks:motor-1',
        element: 'motor',
        property: 'temperature'
    },
    SIG_CUR_03: {
        component: 'org.pzks:battery-1',
        element: 'battery',
        property: 'current'
    },
    SIG_VOL_04: {
        component: 'org.pzks:battery-1',
        element: 'battery',
        property: 'voltage'
    },
    SIG_SOC_06: {
        component: 'org.pzks:battery-1',
        element: 'battery',
        property: 'stateOfCharge'
    },
    SIG_BRK_07: {
        component: 'org.pzks:brakes-1',
        property: 'active'
    },
    SIG_LCK_08: {
        component: 'org.pzks:security-1',
        property: 'locked'
    }
};

// Опис сигналів для інформаційної панелі.
const signalInfo = {
    SIG_VEL_01: { name: 'Швидкість', unit: 'км/год' },
    SIG_RPM_02: { name: 'Оберти двигуна', unit: 'об/хв' },
    SIG_TMP_05: { name: 'Температура двигуна', unit: '°C' },
    SIG_CUR_03: { name: 'Струм батареї', unit: 'А' },
    SIG_VOL_04: { name: 'Напруга батареї', unit: 'В' },
    SIG_SOC_06: { name: 'Заряд батареї', unit: '%' },
    SIG_BRK_07: { name: 'Гальма', unit: '' },
    SIG_LCK_08: { name: 'Блокування', unit: '' }
};

const telemetryGrid = document.getElementById('telemetry-grid');
const logicalGrid = document.getElementById('logical-grid');

// Історичні графіки телеметрії з InfluxDB.

const historySignal = document.getElementById('history-signal');
const historyRange = document.getElementById('history-range');
const historyInfo = document.getElementById('history-info');
const historyCanvas = document.getElementById('history-chart');

const historySignals = {
    SIG_VEL_01: { name: 'Швидкість', unit: 'км/год' },
    SIG_RPM_02: { name: 'Оберти двигуна', unit: 'об/хв' },
    SIG_CUR_03: { name: 'Струм батареї', unit: 'А' },
    SIG_VOL_04: { name: 'Напруга батареї', unit: 'В' },
    SIG_TMP_05: { name: 'Температура двигуна', unit: '°C' },
    SIG_SOC_06: { name: 'Заряд батареї', unit: '%' }
};

let historyChart = null;
// Кольорові зони нормального, попереджувального
// та критичного значень телеметрії.

function getHistoryBands(signal, min, max) {
    const green = 'rgba(38, 155, 88, 0.09)';
    const yellow = 'rgba(217, 154, 24, 0.13)';
    const red = 'rgba(220, 53, 69, 0.12)';

    const bands = {
        SIG_VEL_01: [
            { from: min, to: 45, color: green },
            { from: 45, to: 50, color: yellow },
            { from: 50, to: max, color: red }
        ],

        SIG_TMP_05: [
            { from: min, to: 70, color: green },
            { from: 70, to: 90, color: yellow },
            { from: 90, to: max, color: red }
        ],

        SIG_SOC_06: [
            { from: min, to: 20, color: red },
            { from: 20, to: 60, color: yellow },
            { from: 60, to: max, color: green }
        ],

        SIG_CUR_03: [
            { from: min, to: 30, color: green },
            { from: 30, to: 40, color: yellow },
            { from: 40, to: max, color: red }
        ]
    };

    return bands[signal] ?? [];
}

// Плагін малювання кольорових зон на графіку.
const thresholdBandsPlugin = {
    id: 'thresholdBands',

    beforeDraw(chart, args, options) {
        const { ctx, chartArea, scales } = chart;

        if (!chartArea || !scales.y) return;

        ctx.save();

        // Обмежуємо малювання областю графіка.
        ctx.beginPath();
        ctx.rect(
            chartArea.left,
            chartArea.top,
            chartArea.right - chartArea.left,
            chartArea.bottom - chartArea.top
        );
        ctx.clip();

        for (const band of options.bands ?? []) {
            const first = scales.y.getPixelForValue(band.from);
            const second = scales.y.getPixelForValue(band.to);

            const top = Math.min(first, second);
            const bottom = Math.max(first, second);

            ctx.fillStyle = band.color;

            ctx.fillRect(
                chartArea.left,
                top,
                chartArea.right - chartArea.left,
                bottom - top
            );
        }

        ctx.restore();
    }
};

// Завантаження історичних даних із History API.
async function loadHistoryChart() {
    const signal = historySignal.value;
    const period = historyRange.value;
    const info = historySignals[signal];

    historyInfo.textContent = 'Завантаження історичних даних...';

    try {
        const response = await fetch(
            `http://localhost:8766/api/history?signal=${signal}&range=${period}`
        );

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const result = await response.json();

        const labels = [];
        const values = [];
        const points = result.points;

        // Формування графіка з урахуванням пропусків телеметрії.
        for (let i = 0; i < points.length; i++) {
            const currentTime = new Date(points[i].time);
            const currentValue = Number(points[i].value);

            if (i > 0) {
                const previousTime = new Date(points[i - 1].time);
                const previousValue = Number(points[i - 1].value);

                const difference =
                    currentTime.getTime() - previousTime.getTime();

                // Пропуски до 20 секунд заповнюємо інтерполяцією.
                if (difference > 2000 && difference <= 20000) {
                    const steps = Math.floor(difference / 1000);

                    for (let j = 1; j < steps; j++) {
                        const ratio = j / steps;

                        const interpolatedValue =
                            previousValue +
                            (currentValue - previousValue) * ratio;

                        const interpolatedTime = new Date(
                            previousTime.getTime() + difference * ratio
                        );

                        labels.push(
                            interpolatedTime.toLocaleTimeString('uk-UA')
                        );

                        values.push(interpolatedValue);
                    }
                }

                // Пропуски понад 20 секунд залишаємо розривами.
                if (difference > 20000) {
                    labels.push('');
                    values.push(null);
                }
            }

            labels.push(currentTime.toLocaleTimeString('uk-UA'));
            values.push(currentValue);
        }
        if (historyChart) {
            historyChart.destroy();
        }

        historyChart = new Chart(historyCanvas, {
            plugins: [thresholdBandsPlugin],
            type: 'line',

            data: {
                labels: labels,

                datasets: [{
                    label: `${info.name} (${info.unit})`,
                    data: values,
                    borderColor: '#2867a5',
                    backgroundColor: 'rgba(40, 103, 165, 0.12)',
                    borderWidth: 2,
                    fill: false,
                    tension: 0.25,
                    spanGaps: false,
                    pointRadius: 0,
                    pointHitRadius: 8
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,

                interaction: {
                    intersect: false,
                    mode: 'index'
                },

                plugins: {
                    legend: {
                        display: true,
                        position: 'top'
                    },

                    thresholdBands: {
                        bands: getHistoryBands(
                            signal,
                            Math.min(...values.filter(v => v !== null)),
                            Math.max(...values.filter(v => v !== null))
                        )
                    }
                },

                scales: {
                    x: {
                        ticks: {
                            maxTicksLimit: 6,
                            maxRotation: 0
                        }
                    },

                    y: {
                        title: {
                            display: true,
                            text: info.unit
                        }
                    }
                }
            }
        });

        historyInfo.textContent =
            `Сигнал: ${info.name}. Отримано точок: ${result.count}. Період: ${period}.`;

    } catch (error) {
        console.error('[HISTORY] Помилка завантаження:', error);

        historyInfo.textContent =
            'Не вдалося завантажити історичні дані. Перевірте роботу History API.';
    }
}

// Зміна сигналу або часового періоду.
historySignal.addEventListener('change', loadHistoryChart);
historyRange.addEventListener('change', loadHistoryChart);

// Початкове завантаження графіка.
loadHistoryChart();

const signalCards = {};

// Створення карток сигналів.
for (const [id, info] of Object.entries(signalInfo)) {
    const card = document.createElement('div');

    card.className = 'telemetry-card state-unknown';

    card.innerHTML = `
        <div class="telemetry-name"></div>
        <div class="telemetry-value">—</div>
        <div class="telemetry-unit"></div>
        <div class="telemetry-info">
            <span class="state-dot"></span>
            <span class="state-label">Очікування даних</span>
        </div>
    `;

    card.querySelector('.telemetry-name').textContent = info.name;
    card.querySelector('.telemetry-unit').textContent = info.unit;

    signalCards[id] = card;

    if (id === 'SIG_BRK_07' || id === 'SIG_LCK_08') {
        logicalGrid.appendChild(card);
    } else {
        telemetryGrid.appendChild(card);
    }
}

// Форматування значень.
function formatSignalValue(signalId, value) {
    if (signalId === 'SIG_BRK_07') {
        return value ? 'Активні' : 'Неактивні';
    }

    if (signalId === 'SIG_LCK_08') {
        return value === true || value === 1 || value === 'true'
            ? 'Заблоковано'
            : 'Розблоковано';
    }

    if (value === null || value === undefined) {
        return '—';
    }

    return value;
}

// Оновлення однієї картки за останнім отриманим значенням.
function updateSignalCard(id, sample) {
    const card = signalCards[id];

    if (!card || !sample) return;

    const value = card.querySelector('.telemetry-value');
    const label = card.querySelector('.state-label');

    value.textContent = formatSignalValue(id, sample.value);

    card.classList.remove(
        'state-normal',
        'state-warning',
        'state-critical',
        'state-unknown'
    );

    const hasValue = sample.value !== null &&
        sample.value !== undefined;

    if (!hasValue) {
        card.classList.add('state-unknown');
        label.textContent = 'Очікування даних';
        return;
    }

    const componentState = {
        SIG_VEL_01: elementStates.runningGear,
        SIG_RPM_02: elementStates.motor,
        SIG_TMP_05: elementStates.motor,
        SIG_CUR_03: elementStates.battery,
        SIG_VOL_04: elementStates.battery,
        SIG_SOC_06: elementStates.battery
    }[id];

    if (componentState) {
        card.classList.add(`state-${componentState}`);

        const stateNames = {
            normal: 'Норма',
            warning: 'Попередження',
            critical: 'Аварія',
            unknown: 'Невідомо'
        };

        label.textContent = stateNames[componentState];
    } else {
        card.classList.add('state-unknown');
        label.textContent = 'Дані отримано';
    }

    // Часова позначка доступна при наведенні на картку.
    if (sample.timestamp) {
        card.title = `Час вимірювання: ${
            new Date(sample.timestamp).toLocaleString('uk-UA')
        }`;
    }
}

// Оновлення всієї панелі.
function updateDashboard(state) {
    const telemetry = state.telemetry ?? {};

    // ТЕСТ
    // if (telemetry.SIG_CUR_03) {
    //     telemetry.SIG_CUR_03.value = 35;
    // }

    // if (telemetry.SIG_SOC_06) {
    //     telemetry.SIG_SOC_06.value = 15;
    // }


    for (const id of Object.keys(signalInfo)) {
        const sample = telemetry[id];

        if (sample) {
            updateSignalCard(id, sample);
        } else {
            console.warn(`[DASHBOARD] Відсутній сигнал ${id}`, telemetry);
        }
    }

    document.getElementById('updated-at').textContent =
        state.updated_at
            ? new Date(state.updated_at).toLocaleString('uk-UA')
            : '—';

    document.getElementById('sync-reason').textContent =
        state.sync_reason ?? '—';
}

// Послідовна перевірка нормального, попереджувального
// та аварійного станів із відтворенням звукових сигналів.
document.getElementById('test-states').addEventListener('click', async () => {
    if (!audioEnabled) {
        alert('Спочатку натисніть «Увімкнути звук».');
        return;
    }

    if (visualTestActive) return;

    visualTestActive = true;

    const testButton = document.getElementById('test-states');
    testButton.disabled = true;

    const originalTelemetry = latestTelemetry;
    const originalState = latestState;

    const testState = originalState
        ? JSON.parse(JSON.stringify(originalState))
        : {
            telemetry: {},
            updated_at: new Date().toISOString(),
            sync_reason: 'Тестування станів'
        };

    const testTelemetry = testState.telemetry ?? {};

    // Створюємо відсутні сигнали, якщо телеметрія ще не надійшла.
    for (const id of Object.keys(signalInfo)) {
        testTelemetry[id] ??= {
            value: 0,
            timestamp: Date.now()
        };
    }

    // Відображення одного тестового набору значень.
    function showTestStage(values) {
        for (const [id, value] of Object.entries(values)) {
            testTelemetry[id].value = value;
            testTelemetry[id].timestamp = Date.now();
        }

        latestTelemetry = testTelemetry;

        updateVisualStates(testTelemetry);

        updateDashboard({
            ...testState,
            telemetry: testTelemetry,
            updated_at: new Date().toISOString()
        });

        updateComponentPanel();
    }

    const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

    try {
        testButton.textContent = 'Тестування...';

        // 1. Нормальний стан — зелений.
        showTestStage({
            SIG_SOC_06: 80,
            SIG_CUR_03: 10,
            SIG_TMP_05: 45,
            SIG_VEL_01: 20
        });

        await wait(1200);

        // 2. Попереджувальний стан — жовтий + короткий сигнал.
        showTestStage({
            SIG_SOC_06: 50,
            SIG_CUR_03: 35,
            SIG_TMP_05: 75,
            SIG_VEL_01: 47
        });

        await wait(1500);

        // 3. Аварійний стан — червоний + два сигнали.
        showTestStage({
            SIG_SOC_06: 15,
            SIG_CUR_03: 45,
            SIG_TMP_05: 95,
            SIG_VEL_01: 55
        });

        await wait(1800);

    } finally {
        // Повертаємо останню реальну телеметрію.
        latestTelemetry = originalTelemetry;
        latestState = originalState;

        if (originalState) {
            updateVisualStates(originalTelemetry);
            updateDashboard(originalState);
            updateComponentPanel();
        } else {
            showTestStage({
                SIG_SOC_06: 80,
                SIG_CUR_03: 10,
                SIG_TMP_05: 45,
                SIG_VEL_01: 20
            });
        }

        visualTestActive = false;
        testButton.disabled = false;
        testButton.textContent = 'Тест станів';
    }
});

// Автоматичне тестування FPS за різної частоти оновлення телеметрії.
document.getElementById('test-performance')
    .addEventListener('click', async () => {

        if (performanceTestActive || visualTestActive) return;

        if (!latestState || !latestState.telemetry) {
            alert('Спочатку дочекайтеся отримання телеметрії.');
            return;
        }

        performanceTestActive = true;
        visualTestActive = true;

        const button = document.getElementById('test-performance');
        const resultsContainer =
            document.getElementById('performance-results');

        button.disabled = true;
        button.textContent = 'Тестування...';

        const originalTelemetry = latestTelemetry;
        const originalState = latestState;

        const benchmarkState =
            JSON.parse(JSON.stringify(originalState));

        const benchmarkTelemetry = benchmarkState.telemetry;

        // Частоти оновлення телеметрії для перевірки.
        const testRates = [1, 5, 10, 20, 50];

        // Тривалість кожного вимірювання.
        const testDuration = 10000;

        const results = [];

        const wait = ms =>
            new Promise(resolve => setTimeout(resolve, ms));

        resultsContainer.textContent =
            'Виконується тестування. Не перемикайте вкладку браузера.';

        try {
            for (const rate of testRates) {
                const interval = 1000 / rate;

                let updates = 0;

                // Початковий стан лічильника кадрів.
                const startFrames = renderedFrames;
                const startTime = performance.now();

                // Імітація надходження нових оновлень.
                const updateTimer = setInterval(() => {
                    benchmarkState.updated_at =
                        new Date().toISOString();

                    latestTelemetry = benchmarkTelemetry;

                    updateVisualStates(
                        benchmarkTelemetry,
                        false
                    );

                    updateDashboard(benchmarkState);
                    updateComponentPanel();

                    updates++;
                }, interval);

                await wait(testDuration);

                clearInterval(updateTimer);

                const elapsed =
                    (performance.now() - startTime) / 1000;

                const frames =
                    renderedFrames - startFrames;

                const fps = frames / elapsed;

                results.push({
                    rate,
                    updates,
                    frames,
                    fps
                });

                console.log(
                    `[PERFORMANCE] ${rate} Hz | ` +
                    `FPS: ${fps.toFixed(2)} | ` +
                    `Оновлень: ${updates}`
                );
            }

            // Формування таблиці результатів.
            let table = `
                <table>
                    <thead>
                        <tr>
                            <th>Телеметрія</th>
                            <th>Оновлень</th>
                            <th>Кадрів</th>
                            <th>FPS</th>
                        </tr>
                    </thead>
                    <tbody>
            `;

            for (const result of results) {
                table += `
                    <tr>
                        <td>${result.rate} Гц</td>
                        <td>${result.updates}</td>
                        <td>${result.frames}</td>
                        <td>${result.fps.toFixed(2)}</td>
                    </tr>
                `;
            }

            table += `
                    </tbody>
                </table>
                <p>
                    Тривалість кожного тесту:
                    ${testDuration / 1000} секунд.
                </p>
            `;

            resultsContainer.innerHTML = table;

            console.log(
                '[PERFORMANCE] Підсумкові результати:',
                results
            );

        } catch (error) {
            console.error(
                '[PERFORMANCE] Помилка тестування:',
                error
            );

            resultsContainer.textContent =
                'Помилка під час вимірювання продуктивності.';

        } finally {
            // Повернення до реальної телеметрії.
            latestTelemetry = originalTelemetry;
            latestState = originalState;

            updateVisualStates(originalTelemetry);
            updateDashboard(originalState);
            updateComponentPanel();

            visualTestActive = false;
            performanceTestActive = false;

            button.disabled = false;
            button.textContent = 'Тест продуктивності';
        }
    });


// Відображення стану WebSocket-з'єднання.
function setConnectionStatus(connected) {
    document.getElementById('connection-indicator')
        .classList.toggle('connected', connected);

    document.getElementById('connection-text').textContent =
        connected ? 'З’єднання встановлено' : 'Немає з’єднання';
}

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

    scooterElements = model.elements;

    prepareElementMaterials();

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

    componentPanel.classList.remove('visible');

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
    updateComponentPanel();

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
const resizeObserver = new ResizeObserver(() => {
    const width = container.clientWidth;
    const height = container.clientHeight;

    if (width === 0 || height === 0) return;

    camera.aspect = width / height;
    camera.updateProjectionMatrix();

    renderer.setSize(width, height);
});

resizeObserver.observe(container);

// Анімація переднього та заднього коліс
function animateWheels(deltaTime) {
    const speedMs = currentSpeedKmh / 3.6;
    const wheelRadius = 0.16;
    const angularSpeed = speedMs / wheelRadius;

    const rearWheels = scooterElements.get('runningGear') ?? [];
    const frontWheels = scooterElements.get('frontWheel') ?? [];

    for (const wheel of [...rearWheels, ...frontWheels]) {
        wheel.rotation.x -= angularSpeed * deltaTime;
    }
}

// Пульсація червоного підсвічування аварійних компонентів.
function animateCriticalPulse(timeSeconds) {
    const pulse = 0.5 + 0.5 * Math.sin(timeSeconds * 4);

    for (const element of ['battery', 'motor', 'runningGear']) {
        if (elementStates[element] !== 'critical') {
            continue;
        }

        const nodes = scooterElements.get(element) ?? [];

        for (const root of nodes) {
            root.traverse((object) => {
                if (!object.isMesh || !object.userData.dtMaterialsPrepared) {
                    return;
                }

                const materials = Array.isArray(object.material)
                    ? object.material
                    : [object.material];

                for (const material of materials) {
                    if (material.emissive) {
                        material.emissiveIntensity = 0.2 + pulse * 0.8;
                    }
                }
            });
        }
    }
}

// Цикл рендерингу
function animate() {
    requestAnimationFrame(animate);

    renderedFrames++;

    const deltaTime = Math.min(wheelClock.getDelta(), 0.05);

    animateWheels(deltaTime);
    animateCriticalPulse(wheelClock.elapsedTime);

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


// Відображення аномалій, виявлених ML-моделлю.
const anomalyBanner = document.createElement('div');

anomalyBanner.id = 'ml-anomaly-alert';
anomalyBanner.hidden = true;

anomalyBanner.style.cssText = `
    position: fixed;
    bottom: 24px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 10000;
    padding: 14px 22px;
    background: #8b2020;
    color: white;
    border: 1px solid #ff7777;
    border-radius: 8px;
    font-size: 15px;
    font-weight: bold;
    box-shadow: 0 4px 16px rgba(0,0,0,0.35);
`;

document.body.appendChild(anomalyBanner);

let anomalyAlertTimeout = null;

function showMLAnomaly(anomaly) {
    if (!anomaly || !anomaly.is_anomaly) return;

    anomalyBanner.textContent =
        `ML: Виявлено аномалію! ` +
        `Оцінка: ${Number(anomaly.anomaly_score).toFixed(4)} ` +
        `| Модель: ${anomaly.detector}`;

    anomalyBanner.hidden = false;

    clearTimeout(anomalyAlertTimeout);

    anomalyAlertTimeout = setTimeout(() => {
        anomalyBanner.hidden = true;
    }, 8000);

    console.warn('[ML ANOMALY]', anomaly);
}

// Підключення до WebSocket-сервера цифрового двійника
const telemetrySocket = new WebSocket('ws://localhost:8765');

telemetrySocket.addEventListener('open', () => {
    setConnectionStatus(true);
    console.log('[WEBSOCKET] З’єднання з сервером встановлено.');
});

telemetrySocket.addEventListener('message', (event) => {
    try {
        const state = JSON.parse(event.data);

        if (visualTestActive || performanceTestActive) return;
        latestState = state;

        const forecast = state.temperature_forecast;

        if (forecast) {
            console.info('[ML FORECAST]', {
                current_temperature: forecast.current_temperature,
                predicted_temperature: forecast.predicted_temperature,
                lower_90: forecast.lower_90,
                upper_90: forecast.upper_90,
                horizon_seconds: forecast.horizon_seconds,
                threshold_c: forecast.threshold_c,
                time_to_threshold_seconds: forecast.time_to_threshold_seconds
            });
        }

        if (state.anomaly) {
            showMLAnomaly(state.anomaly);
        }

        const telemetry = state.telemetry ?? {};
        latestTelemetry = telemetry;
        const speedSignal = telemetry.SIG_VEL_01;

        // Швидкість оновлюється за останнім отриманим значенням.
        // Поле valid та age_seconds не використовуються.
        if (speedSignal && speedSignal.value !== null &&
            speedSignal.value !== undefined) {
            const receivedSpeed = Number(speedSignal.value);

            if (Number.isFinite(receivedSpeed)) {
                currentSpeedKmh = Math.max(0, receivedSpeed);
            }
        }

        let updatedNodes = 0;

        for (const [signalId, binding] of Object.entries(telemetryBindings)) {
            const sample = telemetry[signalId];

            if (!sample) continue;

            // Сигнали, прив'язані до геометричних вузлів моделі.
            if (binding.element) {
                const nodes = scooterElements.get(binding.element) ?? [];

                for (const node of nodes) {
                    node.userData.digitalTwinId = binding.component;

                    node.userData.telemetry ??= {};
                    node.userData.telemetry[binding.property] = sample;

                    updatedNodes++;
                }
            } else {
                // Логічні компоненти без окремої геометрії.
                logicalTelemetry[binding.component] ??= {};
                logicalTelemetry[binding.component][binding.property] = sample;
            }
        }

        // Оновлення кольорів за останніми отриманими значеннями.
        updateVisualStates(telemetry);
        updateDashboard(state);
        updateComponentPanel();

        console.log('[VISUAL] Стани компонентів:', elementStates);
        console.log('[TELEMETRY] Отримано стан:', state);
        console.log('[BINDING] Оновлено вузлів моделі:', updatedNodes);
        console.log('[BINDING] Логічні компоненти:', logicalTelemetry);

    } catch (error) {
        console.error('[WEBSOCKET] Помилка обробки повідомлення:', error);
    }
});

telemetrySocket.addEventListener('close', () => {
    setConnectionStatus(false);
    console.warn('[WEBSOCKET] З’єднання із сервером закрито.');
});

telemetrySocket.addEventListener('error', (error) => {
    setConnectionStatus(false);
    console.error('[WEBSOCKET] Помилка з’єднання:', error);
});

animate();

// Керування панеллю результатів продуктивності

const performancePanel = document.getElementById('performance-panel');
const closePerformanceButton = document.getElementById('close-performance');
const testPerformanceButton = document.getElementById('test-performance');
const workspace = document.getElementById('workspace');

// Закриття панелі
closePerformanceButton?.addEventListener('click', () => {
    performancePanel.hidden = true;
    workspace.classList.add('performance-hidden');
});

// Повторне відкриття під час запуску тесту
testPerformanceButton?.addEventListener('click', () => {
    performancePanel.hidden = false;
    workspace.classList.remove('performance-hidden');
});