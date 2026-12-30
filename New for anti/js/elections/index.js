import { createElectionState } from './state.js';
import { loadElectionBundle } from './data/core-service.js?v=2';
import { initialMonth } from './data/selectors.js';
import { createCountryExplorer } from './country-explorer/index.js?v=isrgov1';
import { renderTimeline } from './timeline/index.js?v=4';
import { briefKeyFor, openBrief } from './briefs/index.js?v=2';
import { openEuropeanParliament } from './briefs/european-parliament.js';

// The regional desk has its own dataset and remains available when the election
// calendar is offline. Keep the menu and calendar shortcut on the same route.
const africaPath = '/politics/africa';
const politicsMenu = document.querySelector('[data-nav-default="politics"] .dropdown');
if (politicsMenu) {
    const link = document.createElement('a');
    link.href = africaPath;
    link.textContent = '아프리카 분쟁';
    politicsMenu.append(link);
}
let africaRoot = null;
const closeAfrica = () => {
    africaRoot?.remove();
    africaRoot = null;
    politicsMenu?.querySelector('a[href="/politics/africa"]')?.classList.remove('active');
};
const state = createElectionState();
let host = null;
// Restoring a deep link walks through showCountry/showUsaState, each of
// which reports its own route; letting those writes through would truncate
// the URL to whatever step it had reached. The final route is written once,
// replacing rather than stacking a history entry for a link already open.
let restoring = false;
let bundle = null;
let explorer = null;
let opening = null;

const warPath = '/politics/ru-ua';
const warMenu = document.querySelector('[data-nav-default="politics"] .dropdown');
const warLink = document.createElement('a');
warLink.href = warPath;
warLink.textContent = '러-우 전쟁';
warMenu?.append(warLink);
let warRoot;

function closeWar() {
    warRoot?.remove();
    warRoot = null;
    warLink.classList.remove('active');
}

async function openWar(adapter) {
    adapter.setPanels({ left: false, right: false });
    adapter.setHeader('러-우 전쟁', '주택 피해와 재건 자원');
    warMenu?.querySelector('[data-target="politics"]')?.classList.remove('active');
    warLink.classList.add('active');
    const root = document.createElement('section');
    root.className = 'ru-study';
    root.setAttribute('aria-label', '러-우 전쟁 피해와 재건 자원');
    root.textContent = '지역 자료를 불러오는 중입니다.';
    adapter.roots.modal.parentElement.append(root);
    warRoot = root;
    try {
        const { mountStudy } = await import('./ru-ua/index.js');
        if (root.isConnected) await mountStudy(root);
    } catch {
        root.innerHTML = '<p role="alert">재건 자료를 불러오지 못했습니다. <a href="/politics/ru-ua">다시 시도</a></p>';
    }
}

const render = async () => {
    if (!host || !bundle || !explorer) return;
    const current = state.get();
    if (current.mode === 'country' && current.iso3) {
        host.setPanels({ timeline: false, country: true, left: false, right: true });
        // showCountry() is async (USA/CHN fetch a chart before building the
        // shell) -- missing this await let openWorld()'s `await render()`
        // resolve before `shell` existed, so a fresh load at a country+screen
        // URL (/politics/USA/executive) called explorer.openScreen() while
        // shell was still null and silently no-opped, dropping the screen.
        await explorer.showCountry(current.iso3);
        return;
    }
    host.setPanels({ timeline: true, country: false, left: true, right: false });
    renderTimeline(host.roots.timeline, {
        calendar: bundle.calendar,
        countries: bundle.countries,
        // 브리핑을 그릴 수 있는 일정만 버튼이 된다. 창은 지도 위에 열리므로 왼쪽
        // 일정 목록은 그대로 보인다 -- 누른 줄과 창이 같이 보인다.
        briefFor: (event) => briefKeyFor(event, bundle),
        onBriefOpen: (key, event) => openBrief(key, { bundle, modal: explorer.modal, event }),
        shortcuts: SHORTCUTS.filter(({ key, world }) => world || bundle.countries.has(key)),
        onShortcut: openShortcut,
    });
    await explorer.showWorld();
};

// 세계 일정 칩 줄의 국가 바로가기. 딥링크 복원(openWorld)과 같은 순서로 연다:
// 국가 모드로 바꾼 뒤 그 나라의 선거 화면을 띄운다. state.set 이 부른 render 는
// 뒤따르는 호출이 navSeq 로 덮는다.
const SHORTCUTS = [
    { key: 'africa', ko: '아프리카', title: '분쟁과 자원 보기', world: true },
    { key: 'USA', ko: '미국', title: '미국 선거·슈퍼팩 화면으로 이동' },
    { key: 'ISR', ko: '이스라엘', title: '이스라엘 선거 분석 탭으로 이동' },
    { key: 'ru-ua', ko: '러-우 전쟁', title: '주택 피해·광산·농경지와 소유권', world: true },
    { key: 'european-parliament', ko: '유럽의회', title: '유럽의회 의석과 의장단 보기', world: true },
];
const openShortcut = async (iso3) => {
    if (iso3 === 'ru-ua') return window.location.assign(warPath);
    if (!explorer) return;
    if (iso3 === 'africa') {
        window.location.assign(africaPath);
        return;
    }
    if (iso3 === 'european-parliament') {
        await openEuropeanParliament({ modal: explorer.modal, root: host.roots.modal });
        return;
    }
    if (!bundle?.countries.has(iso3)) return;
    state.set({ mode: 'country', iso3 });
    if (iso3 === 'USA') {
        await explorer.showCountry('USA', { electionMode: true });
        return;
    }
    await render();
    if (state.get().iso3 === iso3) explorer.openScreen('election_analysis');
};

state.subscribe(() => { render(); });

const openWorld = async (nextHost) => {
    closeWar();
    closeAfrica();
    if (nextHost.readRoute?.()?.country === 'RU-UA') {
        host = nextHost;
        return openWar(nextHost);
    }
    host = nextHost;
    const route = host.readRoute?.() || {};
    if (route.country === 'AFRICA') {
        host.setPanels({ left: false, right: false });
        host.setHeader('아프리카', '분쟁과 자원');
        politicsMenu?.querySelector('[data-target="politics"]')?.classList.remove('active');
        politicsMenu?.querySelector('a[href="/politics/africa"]')?.classList.add('active');
        const root = document.createElement('section');
        root.className = 'africa-desk';
        root.setAttribute('aria-label', '아프리카 분쟁과 자원');
        root.textContent = '분쟁 기록을 불러오는 중입니다.';
        host.roots.modal.parentElement.append(root);
        africaRoot = root;
        try {
            const { mountAfrica } = await import('./africa/index.js');
            if (root.isConnected) await mountAfrica(root, route.screen, host);
        } catch {
            root.innerHTML = '<p role="alert">분쟁 기록을 불러오지 못했습니다. <a href="/politics/africa">다시 시도</a></p>';
        }
        return;
    }
    try {
        if (!opening) opening = loadElectionBundle();
        bundle = await opening;
        // The legacy shell creates a fresh adapter when a user returns to this
        // view, so bind the explorer to the current adapter every time.
        explorer = createCountryExplorer({
            host,
            bundle,
            onCountryOpen: (iso3) => state.set({ mode: 'country', iso3 }),
            onBack: () => state.set({ mode: 'world', iso3: null }),
            onRoute: (route) => { if (!restoring) host.writeRoute?.(route); },
        });
        const month = state.get().month || initialMonth(bundle.calendar);
        if (route.country && bundle.countries.get(route.country)) {
            restoring = true;
            try {
                state.set({ mode: 'country', iso3: route.country, month });
                if (route.country === 'USA' && route.view === 'finance' && !route.state) {
                    await explorer.showCountry('USA', { electionMode: true });
                } else {
                    await render();
                }
                if (route.state) {
                    await explorer.showUsaState(route.state, {
                        financeMode: route.view === 'finance',
                        district: route.district || null,
                    });
                } else if (route.screen) {
                    explorer.openScreen(route.screen);
                }
            } finally {
                restoring = false;
            }
            host.writeRoute?.(route, { replace: true });
            return;
        }
        state.set({ mode: 'world', iso3: null, month });
        await opening;
        await render();
    } catch (error) {
        host.setPanels({ timeline: true, country: false, left: true, right: false });
        host.roots.timeline.innerHTML = `<div class="panel-header"><h2>선거 데이터 연결 대기</h2><p>${String(error.message || error)}</p></div>`;
    }
};

const unmount = () => {
    closeAfrica();
    explorer?.modal?.close();
    closeWar();
    host?.roots?.timeline?.classList.add('hidden');
    host?.roots?.country?.classList.add('hidden');
};

window.ElectionApp = { openWorld, unmount };
window.dispatchEvent(new Event('electionapp:ready'));
