// Shipping capacity UI.
//
// The Python engine owns every calculation. This layer normalizes the static
// shipping_capacity_v1 snapshot, labels each number with how it was produced
// (observed / estimated / scenario), and renders three dashboard views.
//
// The data-contract boundary below (normalizeSnapshot, INPUT_STATUS) comes from
// the Codex foundation and is deliberately the only place snapshot fields are
// read; everything after it works on already-validated values.
(() => {
  const DATA_URL = '/public/data/shipping_capacity_v1.json';
  // The scenario grid is ~90% of the screen payload by size but only needed
  // once a simulator is opened, so it ships as its own file and is fetched
  // lazily instead of bloating every fleet/route/chokepoint list load.
  const GRID_URL = '/public/data/shipping_capacity_scenario_grid_v1.json';

  const VIEW_META = {
    shipping_fleet: {
      eyebrow: 'OBSERVED FLEET',
      title: '글로벌 선대',
      desc: 'UNCTAD가 연간 집계한 세계 상선 선복량과 선종별 구성입니다. 이 화면의 숫자만 관측값이며, 나머지 화면은 이 선대를 기준으로 한 추정·시나리오입니다.'
    },
    shipping_routes: {
      eyebrow: 'ROUTE CAPACITY',
      title: '항로 운항 선복량',
      desc: '현재 선박 위치가 아니라, 대표 화물 흐름을 유지하기 위해 항로에 계속 배치되어야 하는 모델상 서비스 선복량입니다.'
    },
    shipping_chokepoints: {
      eyebrow: 'CHOKEPOINT MONITOR',
      title: '초크포인트 모니터',
      desc: '공식 발표 물량과 AIS 포착 추정량을 구분해 봅니다. 통로를 선택하면 물량·통항 여건·시뮬레이션을 확인할 수 있습니다.'
    },
    shipping_global: {
      eyebrow: 'GLOBAL CARGO FLOWS',
      title: '글로벌 화물 흐름',
      desc: '주요 경제권(현재 42곳)의 컨테이너와 벌크(철광석·석탄·곡물·보크사이트·원유·석유제품·LNG·LPG)가 어디서 어디로, 어느 해협을 지나 움직이는지 봅니다. UN Comtrade 국가 쌍 교역을 대표 항만 사이 최단 바닷길에 얹은 구조이고, 지금 실제로 그 해협을 지나는지는 PortWatch 통항 관측과 나란히 비교합니다.'
    },
    shipping_shadow: {
      eyebrow: 'SHADOW FLEET',
      title: '그림자 선대',
      desc: '제재를 피해 러시아·이란·베네수엘라 원유를 실어 나르는 유조선(그림자 선대)을 조사 기관들의 공개 자료로 수치화했습니다. KSE Institute 월간 트래커, CREA 러시아 화석연료 추적기, OpenSanctions 제재 선박 목록을 매주 모읍니다.'
    },
    shipping_exposure: {
      eyebrow: 'CHOKEPOINT EXPOSURE',
      title: '해협 노출도',
      desc: '나라마다 원유·LNG·석탄·곡물·컨테이너 화물을 수입하거나 수출할 때 몇 %가 어느 해협을 지나는지 봅니다. 글로벌 화물 흐름과 같은 UN Comtrade 국가 쌍 교역을 항로에 얹어 해협별로 다시 묶은 값이고, 막혔을 때 바다로 돌아갈 길이 있는지도 함께 표시합니다.'
    },
    shipping_intra_asia: {
      eyebrow: 'INTRA-ASIA MONITOR',
      title: '역내 아시아',
      desc: '중국·일본·한국·대만·동남아의 컨테이너 기항과 역내 해협 통항을 전년 대비로 봅니다. 원양 항로에서 선박이 빠질 때 로컬 해운이 실제로 줄어드는지 확인하는 관측 화면이며, 봉쇄 시뮬레이터의 캐스케이딩 모델 예상과 나란히 둡니다.'
    },
    shipping_simulator: {
      eyebrow: 'SHOCK SIMULATOR',
      title: '봉쇄 시뮬레이터',
      desc: '해협을 고르고 봉쇄가 번지는 순서대로 봅니다. 선복 흡수·백로그 → 정기 서비스(TEU) → 다른 항로·역내 아시아로의 캐스케이딩. ①~④는 엔진이 미리 계산한 값이고, ⑤ 영향 화물·수입국은 해협 노출도와 같은 국가 쌍 교역에 봉쇄 기간·강도를 곱해 브라우저에서 바로 계산합니다.'
    },
    shipping_netzero: {
      eyebrow: 'NET ZERO PATHWAY',
      title: 'CII·Net Zero',
      desc: 'IMO 2050 넷제로 전략의 중간 관문인 CII 감축 일정(2026–2030)에 대응해 감속·개조가 유효 선복량을 얼마나 잠식하는지 봅니다. 2050년까지의 전체 경로가 아니라 현재 확정된 감축 계수 구간만 다룹니다.'
    },
    shipping_arctic: {
      eyebrow: 'NORTHERN SEA ROUTE',
      title: '북극항로',
      desc: '항로선 위 6개 구간의 해빙 농도(NSIDC 일별 위성 자료)로 북극항로가 언제 열리고 닫히는지 선급별로 판정하고, 다음 시즌을 전망합니다. 부산→로테르담 거리·일수를 수에즈·희망봉 항로와 비교합니다. 매일 자동 갱신됩니다.'
    },
    shipping_fueleu: {
      eyebrow: 'FUELEU MARITIME',
      title: 'FuelEU 풀링',
      desc: 'EU 기항 선박의 연료 온실가스 집약도 규제(FuelEU Maritime)입니다. 한도보다 깨끗한 선박은 잉여를, 못 미치는 선박은 부족을 갖고 풀링으로 거래합니다. 규칙, 풀 가격 추이, 선종·연료별 수급 구조, 선박별 판정을 한 화면에 모았습니다.'
    },
    shipping_regcost: {
      eyebrow: 'COMPLIANCE COST',
      title: '규제 비용 한눈에',
      desc: 'EU에 기항하는 항차 하나에는 EU ETS 배출권과 FuelEU 부족분이 함께 붙습니다. 연료량·연료·항차 범위를 넣으면 두 비용을 합쳐 보여 주고, 같은 항차가 연도별 규정 강화로 얼마나 비싸지는지 비교합니다.'
    },
    shipping_carbon: {
      eyebrow: 'CARBON FINANCE',
      title: '해운 탄소금융',
      desc: '같은 해운사의 EU ETS 배출권 조달 부족량을 금융사의 고정가격 공급·선물 헤지와 연결합니다. 가격손익이 상쇄돼도 증거금과 실물 인수대금이 고객 수금보다 먼저 나가면 추가 자금이 필요하다는 점을 날짜별로 보여 줍니다. 가상 고객·가상 가격의 교육용 시나리오입니다.'
    },
    shipping_bunker: {
      eyebrow: 'BUNKER COST',
      title: '항차 연료비·우회',
      desc: '배 한 척이 항차 하나에 연료(벙커)를 얼마나 쓰고 얼마를 내는지 봅니다. 원양 항로는 항로·배 크기·속도로, 역내 아시아는 허브 항만 사이 구간과 루프로 계산합니다. 하루 소비량은 EMSA MRV 공개 데이터, 연료 가격은 가정값입니다.'
    },
    shipping_bunker_cascade: {
      eyebrow: 'BLOCKADE BUNKER DEMAND',
      title: '봉쇄 시 연료 수요',
      desc: '봉쇄 시뮬레이터의 컨테이너 흐름(홍해 봉쇄 → 희망봉 우회 → 다른 항로·역내 아시아에서 선복 차출)을 연료로 바꿔 봅니다. 우회로 매달 연료를 얼마나 더 태우는지, 그것이 세계 전체 순증인지 다른 항로에서 옮겨 온 것인지, 역내 아시아 벙커 수요가 얼마나 줄어드는지 시나리오·개월별로 보여 줍니다.'
    },
    shipping_bunker_trade: {
      eyebrow: 'BUNKER TRADING',
      title: '트레이드 흐름',
      desc: '벙커 트레이더가 공급자에게서 사서 선주에게 파는 거래 한 건을 계약부터 결제까지 따라갑니다. 신용 한도, 인도 통지 마감, 클레임 기한, 약관 불일치, 스왑 헤지가 어떻게 맞물리는지 보여 주는 가상 데모입니다.'
    },
    shipping_bunker_market: {
      eyebrow: 'BUNKER MARKET',
      title: '벙커 시장 데이터',
      desc: 'EU 항구를 오가는 선박이 선종별로 연료를 얼마나 쓰는지 EMSA MRV 공개 보고로 봅니다. 연료량은 에너지를 VLSFO 발열량으로 환산한 값입니다.'
    }
  };

  // Groups by question, container flows first: where the boxes go (global,
  // intra-Asia), what happens at the gates (monitor, then what if one closes),
  // the fleet and routes behind it, then regulation and fuel costs. A group's
  // first view is its landing page; the rest are sub-tabs.
  const VIEW_GROUPS = [
    { label: '화물 흐름', views: [['shipping_global', '글로벌 화물 흐름'], ['shipping_intra_asia', '역내 아시아']] },
    { label: '초크포인트', views: [['shipping_chokepoints', '초크포인트 모니터'], ['shipping_exposure', '해협 노출도'], ['shipping_simulator', '봉쇄 시뮬레이터'], ['shipping_shadow', '그림자 선대']] },
    { label: '선대·항로', views: [['shipping_fleet', '글로벌 선대'], ['shipping_routes', '항로 운항 선복량'], ['shipping_arctic', '북극항로']] },
    { label: '탈탄소 규제 비용', views: [['shipping_regcost', '규제 비용 한눈에'], ['shipping_fueleu', 'FuelEU 풀링'], ['shipping_netzero', 'CII·Net Zero']] },
    { label: '벙커(선박유)', views: [['shipping_bunker', '항차 연료비·우회'], ['shipping_bunker_cascade', '봉쇄 시 연료 수요'], ['shipping_bunker_market', '벙커 시장 데이터']] },
    // Both run on made-up customers and prices: kept together and labelled as demos.
    { label: '트레이딩 (데모)', views: [['shipping_carbon', 'EU ETS 탄소금융'], ['shipping_bunker_trade', '벙커 트레이드']] }
  ];

  const SHIP_TYPE_LABELS = {
    dry_bulk: '벌크선',
    tanker: '유조선',
    container: '컨테이너선',
    general_cargo: '일반화물선',
    lng: 'LNG선',
    other: '기타 선박'
  };

  // Chart colours are deliberately fixed hex, not CSS variables: canvas cannot
  // resolve var() and silently draws nothing when handed one.
  const SHIP_TYPE_COLORS = {
    dry_bulk: '#38bdf8',
    tanker: '#818cf8',
    container: '#34d399',
    general_cargo: '#fbbf24',
    lng: '#f472b6',
    other: '#64748b'
  };

  const INK = { primary: '#f8fafc', secondary: '#94a3b8', muted: '#64748b' };
  const GRID_LINE = 'rgba(148, 163, 184, 0.10)';

  const INPUT_STATUS = {
    observed_bilateral_sea_weight: ['해상 중량 관측', 'observed', '양자 해상운송 중량 관측값'],
    observed_bilateral_weight_with_route_allocation_proxy: ['관측·항로 배분 추정', 'estimated', '양자 중량 관측값을 대표 항로에 배분한 추정값'],
    comtrade_manufactured_weight_extrapolation_proxy: ['Comtrade 확장 추정', 'estimated', '제조업 표본 중량을 확장한 항로 화물량 추정값']
  };

  let shippingDataPromise = null;
  let scenarioGridPromise = null;
  let activeCharts = [];

  // ---------------------------------------------------------------- helpers

  const escapeHtml = value => String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');

  const finite = value => value !== null && value !== '' && Number.isFinite(Number(value));
  const asArray = value => Array.isArray(value) ? value : [];

  const formatNumber = (value, digits = 0) => finite(value) ? Number(value).toLocaleString('ko-KR', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits
  }) : '—';

  const formatPct = (value, digits = 0) => finite(value) ? `${Number(value).toFixed(digits)}%` : '—';

  const formatDWT = value => {
    if (!finite(value)) return '—';
    const number = Number(value);
    if (number >= 1e9) return `${(number / 1e9).toFixed(2)}B DWT`;
    if (number >= 1e6) return `${(number / 1e6).toFixed(2)}M DWT`;
    if (number >= 1e3) return `${(number / 1e3).toFixed(0)}K DWT`;
    return `${formatNumber(number)} DWT`;
  };

  // Engine-published container_teu_conversion factors, set when data loads:
  // vessel deadweight per slot (for DWT figures) and cargo weight per loaded
  // box (for AIS cargo tonnes). Two different quantities, both from the engine.
  let containerDwtPerTeu = null;
  let containerCargoTonnesPerTeu = null;
  const formatTeuShort = teu => {
    if (teu >= 1e6) return `${(teu / 1e6).toFixed(1)}M TEU`;
    if (teu >= 1e3) return `${(teu / 1e3).toFixed(0)}K TEU`;
    return `${formatNumber(teu)} TEU`;
  };
  // Container DWT keeps DWT as the headline and adds the fleet-ratio TEU in
  // parentheses; every other ship type is unchanged.
  const formatDwtWithTeu = (value, shipType) => {
    const dwt = formatDWT(value);
    if (shipType !== 'container' || !finite(containerDwtPerTeu) || !finite(value)) return dwt;
    return `${dwt} (≈${formatTeuShort(Number(value) / containerDwtPerTeu)})`;
  };

  const formatTonnes = value => {
    if (!finite(value)) return '—';
    const number = Number(value);
    if (number >= 1e9) return `${(number / 1e9).toFixed(2)}B t`;
    if (number >= 1e6) return `${(number / 1e6).toFixed(2)}M t`;
    if (number >= 1e3) return `${(number / 1e3).toFixed(0)}K t`;
    return `${formatNumber(number)} t`;
  };

  const formatDate = value => {
    if (!value) return '—';
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? escapeHtml(value) : parsed.toLocaleDateString('ko-KR');
  };

  const statusMeta = status => INPUT_STATUS[status]
    || (String(status || '').startsWith('scenario_seed')
      ? ['시나리오 시드', 'scenario', '공공 화물량 연결 전의 초기 가정']
      : ['입력 상태 확인', 'neutral', '출처 상태가 정의되지 않은 입력값']);

  // Container routes carry teu_min/teu_max and leave dwt_* null; every other
  // segment is the reverse. Sizing a box ship in DWT is how the industry does
  // not talk about it, so the unit follows the vessel rather than the table.
  const formatReferenceSize = size => {
    if (!size) return '—';
    if (finite(size.teu_min) && finite(size.teu_max)) {
      return `${formatNumber(size.teu_min / 1000, 0)}K–${formatNumber(size.teu_max / 1000, 0)}K TEU`;
    }
    if (finite(size.dwt_min) && finite(size.dwt_max)) {
      return `${formatNumber(size.dwt_min / 1000, 0)}K–${formatNumber(size.dwt_max / 1000, 0)}K DWT`;
    }
    return '—';
  };

  // Each top-level view's own click-into (a chokepoint card, a ship-type
  // filter) rides along as path segments so a shared link, reload, or back
  // button lands on the exact thing that was open, not just the view
  // ("? 는 지워야 하고 ... 이름도 너무 이상하게 하지말고", 2026-12-04 --
  // every value here is already a plain English id/slug a person picked
  // from a label on screen, like a chokepoint's `id` or a ship type's key,
  // so it reads fine straight in the path with no further lookup). The
  // top-level router (app.js's pathForTarget/targetFromPath) already owns
  // the path's first segment (/shipping_fleet etc.); this only ever appends
  // further segments on that same path, and no-ops if a target change
  // already moved us off it.
  const shipSyncUrl = (target, segs, { replace = false } = {}) => {
    if (window.location.pathname.split('/')[1] !== target) return;
    const want = `/${target}${segs.length ? `/${segs.map(encodeURIComponent).join('/')}` : ''}`;
    if (want === window.location.pathname) return;
    window.history[replace ? 'replaceState' : 'pushState']({ target }, '', want);
  };

  // ------------------------------------------------------------- components

  const badge = (label, tier = 'neutral', title = '') =>
    `<span class="shipping-badge ${tier}"${title ? ` title="${escapeHtml(title)}"` : ''}>${escapeHtml(label)}</span>`;

  const kpi = (label, value, note = '', { featured = false, key = '', active = false } = {}) => {
    const clickable = key
      ? ` is-clickable${active ? ' is-active' : ''}" data-shipping-kpi="${escapeHtml(key)}" role="button" tabindex="0`
      : '';
    return `
    <article class="shipping-kpi${featured ? ' featured' : ''}${clickable}">
      <span class="shipping-kpi-label">${escapeHtml(label)}</span>
      <strong>${value}</strong>
      ${note ? `<small>${escapeHtml(note)}</small>` : ''}
    </article>`;
  };

  const panel = (kicker, title, body, aside = '') => `
    <section class="shipping-panel">
      ${title ? `<div class="shipping-panel-heading">
        <div>${kicker ? `<p class="shipping-panel-kicker">${escapeHtml(kicker)}</p>` : ''}<h2>${escapeHtml(title)}</h2></div>
        ${aside}
      </div>` : ''}
      ${body}
    </section>`;

  const definitionRows = rows => `<div class="shipping-definition-list">${rows.map(([label, value]) => `
    <div><span>${escapeHtml(label)}</span><strong>${value}</strong></div>`).join('')}</div>`;

  // A note that would otherwise take a full panel for something the reader
  // consults once. Anchored to its trigger, so it cannot use position:fixed.
  const popover = (id, triggerLabel, title, body) => `
    <span class="shipping-pop" data-shipping-pop="${escapeHtml(id)}">
      <button type="button" class="shipping-pop-trigger" aria-expanded="false" aria-controls="pop-${escapeHtml(id)}">
        <span aria-hidden="true">ⓘ</span> ${escapeHtml(triggerLabel)}
      </button>
      <div class="shipping-pop-body" id="pop-${escapeHtml(id)}" role="dialog" aria-label="${escapeHtml(title)}" hidden>
        <div class="shipping-pop-head">
          <strong>${escapeHtml(title)}</strong>
          <button type="button" class="shipping-pop-close" aria-label="닫기">✕</button>
        </div>
        ${body}
      </div>
    </span>`;

  // Coastline for the detail map. Same source app.js already uses, so the
  // browser cache is usually warm by the time a chokepoint is opened.
  const COUNTRIES_GEOJSON = 'https://raw.githubusercontent.com/johan/world.geo.json/master/countries.geo.json';
  // Keep the location panel useful at a glance: the pin alone does not tell a
  // reader whether a strait sits between Iran/Oman, Yemen/Djibouti, etc.
  // These are labels on top of the shared country GeoJSON, not a substitute
  // for a geographic boundary source.
  const CHOKEPOINT_COUNTRY_LABELS = {
    suez: [['이집트', 30.7, 29.8], ['이스라엘', 34.9, 31.3], ['사우디아라비아', 38.4, 27.2]],
    bab_el_mandeb: [['예멘', 45.3, 14.4], ['지부티', 43.1, 11.9], ['에리트레아', 39.6, 15.1]],
    hormuz: [['이란', 55.6, 27.6], ['UAE', 55.3, 25.2], ['오만', 58.1, 24.2]],
    panama: [['파나마', -79.8, 9.2], ['코스타리카', -83.1, 9.9], ['콜롬비아', -77.0, 7.1]],
    malacca: [['말레이시아', 101.9, 4.5], ['싱가포르', 103.8, 1.35], ['인도네시아', 103.0, -1.2]]
  };
  let worldGeoPromise = null;
  const loadWorldGeo = () => {
    if (!worldGeoPromise) {
      worldGeoPromise = fetch(COUNTRIES_GEOJSON, { cache: 'force-cache' })
        .then(response => response.ok ? response.json() : Promise.reject(new Error(`HTTP ${response.status}`)))
        .catch(error => { worldGeoPromise = null; throw error; });
    }
    return worldGeoPromise;
  };

  /**
   * Equirectangular mini map centred on one chokepoint.
   *
   * Built as inline SVG rather than a deck.gl layer: this sits inside a
   * scrolling panel that deck does not own, and the view never pans or zooms,
   * so a full map engine would cost a canvas and a controller for a picture.
   */
  const renderMiniMap = async (host, point, spanDeg = 20) => {
    const [lon, lat] = point.coordinates || [];
    if (!finite(lon) || !finite(lat)) {
      host.innerHTML = '<p class="shipping-empty">좌표 없음</p>';
      return;
    }

    const W = 300;
    const H = 300;
    const lonSpan = spanDeg;
    const latSpan = spanDeg * (H / W) * Math.cos(lat * Math.PI / 180);
    const x = lo => ((lo - (lon - lonSpan / 2)) / lonSpan) * W;
    const y = la => H - ((la - (lat - latSpan / 2)) / latSpan) * H;

    let paths = '';
    try {
      const geo = await loadWorldGeo();
      const ringToPath = ring => {
        // Skip rings entirely outside the frame before projecting them.
        let inside = false;
        for (const [lo, la] of ring) {
          if (Math.abs(lo - lon) < lonSpan && Math.abs(la - lat) < latSpan) { inside = true; break; }
        }
        if (!inside) return '';
        return 'M' + ring.map(([lo, la]) => `${x(lo).toFixed(1)},${y(la).toFixed(1)}`).join('L') + 'Z';
      };
      const d = (geo.features || []).map(feature => {
        const g = feature.geometry || {};
        if (g.type === 'Polygon') return g.coordinates.map(ringToPath).join('');
        if (g.type === 'MultiPolygon') return g.coordinates.map(poly => poly.map(ringToPath).join('')).join('');
        return '';
      }).join('');
      paths = `<path d="${d}" fill="#1e293b" stroke="#334155" stroke-width="0.7" />`;
    } catch (_) {
      paths = '';
    }

    const labels = asArray(CHOKEPOINT_COUNTRY_LABELS[point.id]).map(([name, labelLon, labelLat]) => {
      const labelX = x(labelLon);
      const labelY = y(labelLat);
      if (labelX < 8 || labelX > W - 8 || labelY < 10 || labelY > H - 8) return '';
      return `<text x="${labelX.toFixed(1)}" y="${labelY.toFixed(1)}" class="shipping-minimap-country">${escapeHtml(name)}</text>`;
    }).join('');

    host.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" class="shipping-minimap-svg" role="img"
           aria-label="${escapeHtml(point.name_ko)} 위치">
        <rect width="${W}" height="${H}" fill="#0b1220" />
        ${paths}
        ${labels}
        <circle cx="${W / 2}" cy="${H / 2}" r="16" fill="none" stroke="#38bdf8" stroke-width="1" opacity="0.35" />
        <circle cx="${W / 2}" cy="${H / 2}" r="7" fill="#38bdf8" fill-opacity="0.25" stroke="#38bdf8" stroke-width="1.5" />
        <circle cx="${W / 2}" cy="${H / 2}" r="2.5" fill="#e0f2fe" />
      </svg>
      <p class="shipping-note">${formatNumber(Math.abs(lat), 2)}°${lat >= 0 ? 'N' : 'S'} · ${formatNumber(Math.abs(lon), 2)}°${lon >= 0 ? 'E' : 'W'}</p>`;
  };

  const CHOKEPOINT_METRIC_TABS = [
    ['all', '전체'],
    ['container', '컨테이너'],
    ['dry_bulk', '벌크'],
    ['tanker', '탱커']
  ];

  // Daily PortWatch series by ship type as lines: all three types together, or
  // one type alone. A dashed line is the same weekday 52 weeks earlier, which
  // the engine aligns (`metric_histories.<type>.year_ago`); the UI only draws.
  const CHOKEPOINT_RANGES = [['90', '3개월'], ['180', '6개월'], ['365', '1년'], ['730', '2년']];

  // Axis and tooltip in tonnes at the scale of the data: a 50K t/day strait
  // must not print every tick as "0.1M".
  const lineChartOptions = (formatValue, { legend = true, formatTick = formatValue } = {}) => ({
    responsive: true,
    maintainAspectRatio: false,
    animation: { duration: 320 },
    interaction: { mode: 'index', intersect: false },
    plugins: {
      legend: legend
        ? { position: 'bottom', labels: { color: INK.secondary, boxWidth: 22, boxHeight: 2, padding: 14, font: { size: 11 } } }
        : { display: false },
      tooltip: {
        backgroundColor: 'rgba(15, 23, 42, 0.96)',
        borderColor: 'rgba(148, 163, 184, 0.25)',
        borderWidth: 1,
        padding: 10,
        callbacks: {
          label: ctx => `${ctx.dataset.label}: ${finite(ctx.parsed.y) ? formatValue(ctx.parsed.y) : '자료 없음'}`
        }
      }
    },
    scales: {
      x: { grid: { color: 'transparent' }, ticks: { color: INK.muted, font: { size: 10 }, maxTicksLimit: 8, autoSkip: true, maxRotation: 0 } },
      y: { beginAtZero: true, grid: { color: GRID_LINE }, ticks: { color: INK.muted, font: { size: 11 }, callback: value => formatTick(value) } }
    }
  });

  const solidLine = (label, data, color) => ({
    label, data, borderColor: color, backgroundColor: 'transparent',
    borderWidth: 2, pointRadius: 0, pointHitRadius: 6, tension: 0.2, spanGaps: false
  });
  const dashedLine = (label, data, color) => ({
    label, data, borderColor: `${color}99`, backgroundColor: 'transparent',
    borderDash: [5, 4], borderWidth: 1.5, pointRadius: 0, pointHitRadius: 6, tension: 0.2, spanGaps: false
  });

  const typeSeries = (point, key, days) => {
    const metric = point.live?.metric_histories?.[key] || {};
    const history = asArray(metric.history);
    const priorValues = asArray(metric.year_ago?.values);
    const rows = history.map((row, index) => ({
      date: row.date,
      value: finite(row?.value) ? Number(row.value) : null,
      prior: priorValues.length === history.length && finite(priorValues[index]) ? Number(priorValues[index]) : null
    })).slice(-days);
    return { rows, hasPrior: rows.some(row => row.prior !== null) };
  };

  const typeChartOptions = (dates, days) => {
    const options = lineChartOptions(value => `${formatTonnes(value)}/일`, { formatTick: formatTonnes });
    if (days > 180) {
      // Keep full ISO dates in labels/tooltips, but use fewer year-month axis
      // ticks so two-year ranges remain readable on narrow screens.
      options.scales.x.ticks.maxTicksLimit = 4;
      options.scales.x.ticks.callback = value => String(dates[value] || '').slice(0, 7);
    }
    return options;
  };

  const renderObservedTypeComparison = point => {
    const available = CHOKEPOINT_METRIC_TABS.filter(([key]) => point.live?.metrics?.[key]);
    if (!available.length) return '';
    return `
      <section class="shipping-observed-type-comparison" aria-label="선종별 추정 교역량 비교">
        <div class="shipping-observed-type-head">
          <div>
            <span>SHIP TYPE COMPARISON</span>
            <h3>선종별 추정 교역량</h3>
          </div>
          <small>실선 선택 기간 · 점선 52주 전 같은 요일</small>
        </div>
        <div class="shipping-observed-type-controls" role="tablist" aria-label="선종 선택">
          ${available.map(([key, label]) => `<button type="button" data-chokepoint-metric="${key}" role="tab" aria-selected="${key === (point.metricKey || 'all')}">${label}</button>`).join('')}
        </div>
        <div class="shipping-observed-window-controls" role="group" aria-label="그래프 기간 선택">
          ${CHOKEPOINT_RANGES.map(([days, label]) => `<button type="button" data-chokepoint-range="${days}" aria-pressed="${days === '90'}">${label}</button>`).join('')}
        </div>
        <div class="shipping-observed-type-result" data-chokepoint-type-result></div>
      </section>`;
  };

  const bindObservedTypeComparison = (scope, point) => {
    const result = scope.querySelector('[data-chokepoint-type-result]');
    const metricButtons = [...scope.querySelectorAll('[data-chokepoint-metric]')];
    const rangeButtons = [...scope.querySelectorAll('[data-chokepoint-range]')];
    if (!result || !metricButtons.length) return;
    let metricKey = metricButtons.some(button => button.dataset.chokepointMetric === point.metricKey) ? point.metricKey : 'all';
    let days = 90;
    let observedChart = null;

    const destroyChart = () => {
      if (!observedChart) return;
      observedChart.destroy();
      activeCharts = activeCharts.filter(chart => chart !== observedChart);
      observedChart = null;
    };

    const update = () => {
      metricButtons.forEach(button => button.setAttribute('aria-selected', String(button.dataset.chokepointMetric === metricKey)));
      rangeButtons.forEach(button => button.setAttribute('aria-pressed', String(Number(button.dataset.chokepointRange) === days)));
      destroyChart();
      // "전체" draws the three ship types; the all-vessel total stays a summary
      // figure so that one large line does not flatten the others.
      const keys = metricKey === 'all'
        ? CHOKEPOINT_METRIC_TABS.map(([key]) => key).filter(key => key !== 'all' && point.live?.metric_histories?.[key])
        : [metricKey];
      const series = keys.map(key => ({ key, ...typeSeries(point, key, days) })).filter(item => item.rows.length);
      const dates = series[0]?.rows.map(row => row.date) || [];
      const metric = point.live?.metrics?.[metricKey] || {};
      const traffic = trafficSummaryOf(point);
      const comparison = metricKey === 'all' ? traffic : asArray(traffic?.ship_types).find(row => row.metric_key === metricKey);
      const recent = comparison ? comparison.current?.value : metric.current_7d_mean_estimated_trade_tonnes;
      const prior = metric.prior_28d_mean_estimated_trade_tonnes;
      const anyPrior = series.some(item => item.hasPrior);
      const coverage = dates.length ? `표시 이력 ${formatDate(dates[0])}~${formatDate(dates[dates.length - 1])} · ${dates.length}개 일별 지점${dates.length < days ? ' · 선택 기간보다 이력이 짧습니다.' : ''}` : '';
      result.innerHTML = `
        ${series.length
          ? '<div class="shipping-chart-wrap" style="grid-column:1 / -1"><canvas id="shipping-observed-type-chart"></canvas></div>'
          : '<div class="shipping-callout warning" style="grid-column:1 / -1"><strong>선종별 일별 이력이 아직 발행되지 않았습니다.</strong> 아래 7일·28일 평균만 공개되어 있으며, 평균값을 연결해 일별 그래프를 만들지 않습니다.</div>'}
        <p class="shipping-note" style="grid-column:1 / -1;margin-top:4px">${escapeHtml(coverage)}<br>AIS 포착 기반 추정량(톤) · 원유 배럴이나 봉쇄율이 아닙니다. 품목별 발표값은 같은 탭 위쪽의 공식 발표 물량을 보세요.${anyPrior ? ' 점선은 전년 관측자료가 있는 구간만 표시합니다.' : ' 전년 이력 없음.'}</p>
        <div class="shipping-observed-value">
          <span>${metricKey === 'all' ? '전체 선종 최근 7일 일평균' : `${escapeHtml(SHIP_TYPE_LABELS[metricKey] || metricKey)} 최근 7일 일평균`}</span>
          <strong>${formatTonnes(recent)}/일</strong>
          ${renderTrafficComparisons(comparison)}
          <small>직전 28일 대비 ${formatPct(metric.change_pct, 1)}</small>
        </div>
        <div class="shipping-observed-compare">
          <span>직전 28일 기준선</span>
          <b>${formatTonnes(prior)}/일</b>
        </div>`;
      if (!series.length) return;
      const datasets = [];
      series.forEach(item => {
        const color = SHIP_TYPE_COLORS[item.key] || SHIP_TYPE_COLORS.other;
        const label = SHIP_TYPE_LABELS[item.key] || item.key;
        datasets.push(solidLine(label, item.rows.map(row => row.value), color));
        if (item.hasPrior) datasets.push(dashedLine(`${label} 52주 전`, item.rows.map(row => row.prior), color));
      });
      observedChart = createChart(result, 'shipping-observed-type-chart', {
        type: 'line',
        data: { labels: dates.map(date => days > 180 ? String(date) : String(date).slice(5)), datasets },
        options: typeChartOptions(dates, days)
      });
    };

    metricButtons.forEach(button => button.addEventListener('click', () => {
      metricKey = button.dataset.chokepointMetric;
      update();
    }));
    rangeButtons.forEach(button => button.addEventListener('click', () => {
      days = Number(button.dataset.chokepointRange);
      update();
    }));
    update();
  };

  const bindPopovers = root => {
    const close = pop => {
      pop.querySelector('.shipping-pop-body').hidden = true;
      pop.querySelector('.shipping-pop-trigger').setAttribute('aria-expanded', 'false');
    };
    const all = [...root.querySelectorAll('[data-shipping-pop]')];
    all.forEach(pop => {
      const trigger = pop.querySelector('.shipping-pop-trigger');
      const body = pop.querySelector('.shipping-pop-body');
      trigger.addEventListener('click', event => {
        event.stopPropagation();
        const willOpen = body.hidden;
        all.forEach(close);
        body.hidden = !willOpen;
        trigger.setAttribute('aria-expanded', String(willOpen));
      });
      pop.querySelector('.shipping-pop-close').addEventListener('click', () => close(pop));
      body.addEventListener('click', event => event.stopPropagation());
    });
    if (all.length) {
      root.addEventListener('click', () => all.forEach(close));
      document.addEventListener('keydown', event => {
        if (event.key === 'Escape') all.forEach(close);
      });
    }
  };

  const table = (headers, rows) => `
    <div class="shipping-table-wrap">
      <table class="shipping-table">
        <thead><tr>${headers.map(h => `<th${h.align ? ` style="text-align:${h.align}"` : ''}>${escapeHtml(h.label ?? h)}</th>`).join('')}</tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;

  const pageShell = (target, body, data) => {
    const meta = VIEW_META[target];
    const activeGroup = VIEW_GROUPS.find(group => group.views.some(([id]) => id === target)) || VIEW_GROUPS[0];
    const tabs = VIEW_GROUPS.map(group =>
      `<button type="button" class="shipping-tab${group === activeGroup ? ' active' : ''}" data-shipping-view="${group.views[0][0]}">${escapeHtml(group.label)}</button>`
    ).join('');
    const subtabs = activeGroup.views.length > 1
      ? `<nav class="shipping-subtabs" aria-label="${escapeHtml(activeGroup.label)} 세부 화면">${activeGroup.views.map(([id, label]) =>
        `<button type="button" class="shipping-subtab${id === target ? ' active' : ''}" data-shipping-view="${id}" aria-current="${id === target ? 'page' : 'false'}">${escapeHtml(label)}</button>`
      ).join('')}</nav>`
      : '';
    const source = asArray(data.sources)[0];
    return `
      <div class="shipping-shell">
        <header class="shipping-hero">
          <div>
            <p class="shipping-eyebrow">${escapeHtml(meta.eyebrow)}</p>
            <h1>${escapeHtml(meta.title)}</h1>
            <p class="shipping-hero-desc">${escapeHtml(meta.desc)}</p>
          </div>
          <div class="shipping-hero-meta">
            <span>${target === 'shipping_arctic' ? 'NSIDC 해빙 · CHNL 운항 기록' : target === 'shipping_carbon' ? '가상 고객·가상 가격 시나리오' : target === 'shipping_fueleu' ? 'Regulation (EU) 2023/1805 · 공개 자료' : target === 'shipping_regcost' ? 'EU ETS·FuelEU 규정 · 가정 가격' : target === 'shipping_intra_asia' ? 'IMF PortWatch 항만·해협 관측' : target === 'shipping_global' ? 'UN Comtrade · searoute · IMF PortWatch' : target === 'shipping_exposure' ? 'UN Comtrade · searoute' : target === 'shipping_shadow' ? 'KSE · CREA · OpenSanctions' : target === 'shipping_bunker' ? 'EMSA MRV · 가정 가격' : target === 'shipping_bunker_cascade' ? '시뮬레이터 캐스케이드 · EMSA MRV' : target === 'shipping_bunker_trade' ? '가상 거래 · 공개 약관 예시' : target === 'shipping_bunker_market' ? 'EMSA MRV 공개 보고' : `스냅샷 ${formatDate(data.generated_at)}`}</span>
            ${source && !['shipping_chokepoints', 'shipping_global', 'shipping_exposure', 'shipping_shadow', 'shipping_intra_asia', 'shipping_simulator', 'shipping_regcost', 'shipping_carbon', 'shipping_fueleu', 'shipping_arctic', 'shipping_bunker', 'shipping_bunker_cascade', 'shipping_bunker_trade', 'shipping_bunker_market'].includes(target) ?`<a class="shipping-source-link" href="${escapeHtml(source.url)}" target="_blank" rel="noopener">UNCTAD 원문 ↗</a>` : ''}
          </div>
        </header>
        <nav class="shipping-tabs" aria-label="해운 데이터 화면">${tabs}</nav>
        ${subtabs}
        <div class="shipping-content">${body}</div>
      </div>`;
  };

  // ------------------------------------------------------------------ chart

  const destroyCharts = () => {
    activeCharts.forEach(chart => { try { chart.destroy(); } catch (_) { /* already gone */ } });
    activeCharts = [];
  };

  const createChart = (root, canvasId, config) => {
    const canvas = root.querySelector(`#${canvasId}`);
    if (!canvas || typeof Chart === 'undefined') return null;
    const existing = Chart.getChart(canvas);
    if (existing) existing.destroy();
    const chart = new Chart(canvas, config);
    activeCharts.push(chart);
    return chart;
  };

  const chartOptions = ({ horizontal = false, unit = '', stacked = false, rotate = 0, legend = false } = {}) => ({
    responsive: true,
    maintainAspectRatio: false,
    indexAxis: horizontal ? 'y' : 'x',
    animation: { duration: 320 },
    plugins: {
      legend: legend
        ? { position: 'bottom', labels: { color: INK.secondary, boxWidth: 10, usePointStyle: true, padding: 16, font: { size: 11 } } }
        : { display: false },
      tooltip: {
        backgroundColor: 'rgba(15, 23, 42, 0.96)',
        borderColor: 'rgba(148, 163, 184, 0.25)',
        borderWidth: 1,
        padding: 10,
        titleFont: { size: 12 },
        bodyFont: { size: 12 },
        callbacks: {
          label: ctx => `${ctx.dataset.label}: ${formatNumber(ctx.parsed[horizontal ? 'x' : 'y'], 1)} ${unit}`.trim()
        }
      }
    },
    scales: {
      x: {
        stacked,
        grid: { color: horizontal ? GRID_LINE : 'transparent', drawBorder: false },
        ticks: { color: INK.muted, font: { size: 11 }, maxRotation: rotate, minRotation: 0, autoSkip: false }
      },
      y: {
        stacked,
        grid: { color: horizontal ? 'transparent' : GRID_LINE, drawBorder: false },
        ticks: { color: INK.muted, font: { size: 11 } }
      }
    }
  });

  // ----------------------------------------------------------- data contract

  // This adapter is the only snapshot-to-UI boundary. It prevents a Python
  // field rename from silently rendering `undefined` or a false zero.
  const normalizeSnapshot = payload => {
    const fleetRows = asArray(payload.fleet?.fleet_by_type);
    const routes = asArray(payload.routes);
    if (!fleetRows.length || !routes.length) throw new Error('선대 또는 항로 UI 계약 데이터가 비어 있습니다.');

    const displayById = new Map(asArray(payload.live_display)
      .filter(row => row?.chokepoint_id)
      .map(row => [row.chokepoint_id, row]));

    const chokepoints = asArray(payload.chokepoints).map(point => {
      const live = payload.chokepoints_live?.[point.id] || {};
      const display = displayById.get(point.id) || {};
      const metricKey = display.metric_key || point.primary_live_metric || 'all';
      const metric = live.metrics?.[metricKey] || live.metrics?.all || {};
      const shortfall = finite(display.trade_volume_shortfall_fraction)
        ? Number(display.trade_volume_shortfall_fraction)
        : finite(metric.observed_trade_volume_shortfall_fraction)
          ? Number(metric.observed_trade_volume_shortfall_fraction) : null;
      const remaining = finite(display.remaining_trade_volume_ratio)
        ? Number(display.remaining_trade_volume_ratio)
        : finite(metric.remaining_trade_volume_ratio)
          ? Number(metric.remaining_trade_volume_ratio) : null;
      // Render-only: the official reference block and the reconstruction
      // ledger stay exactly as the engine published them.
      const officialCargo = payload.official_cargo_monitor?.chokepoints?.[point.id] || null;
      const reconstruction = point.id === 'hormuz' ? (payload.hormuz_reconstruction || null) : null;
      const annualOutlook = point.id === 'hormuz' ? (payload.hormuz_annual_outlook || null) : null;
      // The Red Sea bypass touches Hormuz (origin) and both Red Sea exits.
      const bypass = ['hormuz', 'bab_el_mandeb', 'suez'].includes(point.id) ? (payload.hormuz_bypass_monitor || null) : null;
      return { ...point, live, display, metricKey, metric, shortfall, remaining, officialCargo, reconstruction, bypass, annualOutlook };
    });

    const conversion = payload.container_teu_conversion || {};
    const positive = value => (finite(value) && value > 0 ? Number(value) : null);
    containerDwtPerTeu = positive(conversion.dwt_per_teu);
    containerCargoTonnesPerTeu = positive(conversion.cargo_tonnes_per_teu);

    return {
      ...payload,
      ui: {
        fleetRows,
        routes,
        chokepoints,
        baseScenarios: asArray(payload.scenario_summary).length ? payload.scenario_summary : asArray(payload.scenarios),
        environment: payload.environment || null
      }
    };
  };

  const loadShippingData = async () => {
    if (!shippingDataPromise) {
      shippingDataPromise = fetch(DATA_URL, { cache: 'no-cache' })
        .then(async response => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          const payload = await response.json();
          if (payload.schema_version !== 'shipping-capacity-v1') throw new Error('지원하지 않는 선복량 데이터 버전입니다.');
          if (payload.ui_delivery_contract?.contract_version !== 'shipping-ui-delivery-v2') {
            throw new Error('해운 화면 데이터 계약 버전이 일치하지 않습니다.');
          }
          return normalizeSnapshot(payload);
        })
        .catch(error => {
          shippingDataPromise = null;
          throw error;
        });
    }
    return shippingDataPromise;
  };

  const loadScenarioGrid = async data => {
    if (!scenarioGridPromise) {
      scenarioGridPromise = (async () => {
        try {
          const response = await fetch(GRID_URL, { cache: 'no-cache' });
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          const payload = await response.json();
          if (payload.schema_version !== 'shipping-capacity-scenario-grid-v1') {
            throw new Error('지원하지 않는 시나리오 격자 데이터 버전입니다.');
          }
          if (payload.bundle_id !== data.bundle_id) {
            throw new Error('시나리오 격자 데이터가 화면 데이터와 버전이 일치하지 않습니다.');
          }
          return payload.ui_scenario_grid;
        } catch (error) {
          scenarioGridPromise = null;
          throw error;
        }
      })();
    }
    return scenarioGridPromise;
  };

  // ------------------------------------------------------------------ views

  // Per-segment detail shown when a fleet KPI is selected. Container ships get
  // a TEU-denominated panel because that is the unit their routes are sized in
  // -- the snapshot leaves dwt_min/max null for every box-ship route.
  const fleetSegmentDetail = (data, shipType) => {
    const routes = data.ui.routes.filter(route => route.ship_type === shipType);
    const label = SHIP_TYPE_LABELS[shipType] || shipType;
    if (!routes.length) {
      return `<p class="shipping-empty">${escapeHtml(label)}으로 분류된 대표 항로가 아직 없습니다.</p>`;
    }

    const isContainer = shipType === 'container';
    const sorted = [...routes].sort((a, b) =>
      (b.baseline?.baseline_required_dwt || 0) - (a.baseline?.baseline_required_dwt || 0));
    const teuRoutes = sorted.filter(r => finite(r.reference_size?.teu_max));
    const teuCeiling = teuRoutes.length ? Math.max(...teuRoutes.map(r => r.reference_size.teu_max)) : null;

    const summary = isContainer && teuCeiling
      ? definitionRows([
          ['대표 항로', `${formatNumber(routes.length)}개`],
          ['최대 선형', `${formatNumber(teuCeiling / 1000, 0)}K TEU`],
          ['선형 구분', [...new Set(sorted.map(r => r.vessel_class_ko).filter(Boolean))].join(' · ') || '—'],
          ['배치 선복량 합', formatDwtWithTeu(sorted.reduce((s, r) => s + (r.baseline?.baseline_required_dwt || 0), 0), shipType)]
        ])
      : definitionRows([
          ['대표 항로', `${formatNumber(routes.length)}개`],
          ['선형 구분', [...new Set(sorted.map(r => r.vessel_class_ko).filter(Boolean))].join(' · ') || '—'],
          ['배치 선복량 합', formatDwtWithTeu(sorted.reduce((s, r) => s + (r.baseline?.baseline_required_dwt || 0), 0), shipType)]
        ]);

    return `
      ${isContainer ? '<div class="shipping-callout info"><strong>컨테이너선은 TEU로 셉니다.</strong> 박스 적재 능력이 곧 서비스 용량이라 스냅샷도 컨테이너 항로에는 DWT 대신 TEU 선형만 기록합니다. 아래 필요 선복량은 비교를 위해 DWT-equivalent로 환산한 값입니다.</div>' : ''}
      <div class="shipping-grid two-columns" style="margin-top:16px">
        ${panel(isContainer ? 'CONTAINER ROUTES' : 'SEGMENT ROUTES', `${label} 대표 항로`, table(
          [
            '항로',
            isContainer ? '선형 (TEU)' : '선형',
            { label: '연간 화물량', align: 'right' },
            { label: '필요 선복량', align: 'right' }
          ],
          sorted.map(route => `<tr>
            <td style="font-weight:500;color:#f1f5f9">${escapeHtml(route.name_ko || route.id)}</td>
            <td>${escapeHtml(route.vessel_class_ko || '—')}<br><small style="color:#64748b">${formatReferenceSize(route.reference_size)}</small></td>
            <td style="text-align:right">${formatTonnes(route.annual_cargo_tonnes)}</td>
            <td style="text-align:right;font-weight:600">${formatDwtWithTeu(route.baseline?.baseline_required_dwt, route.ship_type)}</td>
          </tr>`).join('')
        ), badge(isContainer ? 'TEU 기준 선형' : '모델 추정', isContainer ? 'observed' : 'estimated'))}
        ${panel('SEGMENT PROFILE', `${label} 요약`, summary)}
      </div>`;
  };

  const renderFleet = (data, root) => {
    const fleet = data.fleet || {};
    const rows = [...data.ui.fleetRows].sort((a, b) => b.dwt - a.dwt);
    const byType = type => rows.find(r => r.ship_type === type);
    const SEGMENTS = ['dry_bulk', 'tanker', 'container'];

    const body = `
      <div class="shipping-kpi-grid" id="shipping-fleet-kpis">
        ${kpi('세계 선대 총 선복량', formatDWT(fleet.world_total_dwt), 'UNCTAD 연간 관측 DWT', { featured: true })}
        ${SEGMENTS.map(type => kpi(
          SHIP_TYPE_LABELS[type],
          formatDwtWithTeu(byType(type)?.dwt, type),
          `세계 선대 ${formatPct(byType(type)?.share_pct, 1)} · 클릭 시 상세`,
          { key: type }
        )).join('')}
      </div>
      ${panel('FLEET MIX', '선종별 세계 선복량',
        '<div class="shipping-chart-wrap"><canvas id="shipping-fleet-chart"></canvas></div>',
        `<div class="shipping-panel-tools">
          ${popover('fleet-def', '숫자 읽는 법', '선대 수치를 읽는 법', `
            ${definitionRows([
              ['기준일', escapeHtml(fleet.as_of || '—')],
              ['측정 단위', 'DWT · 재화중량톤'],
              ['컨테이너선', 'TEU 선형으로 별도 표기'],
              ['항로 수치와의 차이', '선대는 관측, 항로는 모델 추정']
            ])}
            <p class="shipping-note">${escapeHtml(fleet.rounding_note || '세계 선대는 관측 DWT이며 항로 필요 선복량과 직접 합산하지 않습니다.')}</p>`)}
          ${badge('연간 관측', 'observed', 'UNCTAD Review of Maritime Transport')}
        </div>`)}
      <div id="shipping-fleet-detail"></div>
      ${panel('WORLD FLEET TABLE', '선종별 상세', table(
        ['선종', { label: '선복량', align: 'right' }, { label: '세계 비중', align: 'right' }, '데이터 성격'],
        rows.map(row => `<tr data-ship-type="${escapeHtml(row.ship_type)}">
          <td><span class="shipping-color-dot" style="background:${SHIP_TYPE_COLORS[row.ship_type] || SHIP_TYPE_COLORS.other}"></span>${escapeHtml(SHIP_TYPE_LABELS[row.ship_type] || row.ship_type)}</td>
          <td style="text-align:right">${formatDwtWithTeu(row.dwt, row.ship_type)}</td>
          <td style="text-align:right">${formatPct(row.share_pct, 1)}</td>
          <td>${badge('연간 관측', 'observed')}</td>
        </tr>`).join('')
      ))}`;

    root.innerHTML = pageShell('shipping_fleet', body, data);

    const chart = createChart(root, 'shipping-fleet-chart', {
      type: 'bar',
      data: {
        labels: rows.map(row => SHIP_TYPE_LABELS[row.ship_type] || row.ship_type),
        datasets: [{
          label: '선복량',
          data: rows.map(row => Number(row.dwt) / 1e6),
          backgroundColor: rows.map(row => SHIP_TYPE_COLORS[row.ship_type] || SHIP_TYPE_COLORS.other),
          borderRadius: 5,
          borderSkipped: false,
          barThickness: 22
        }]
      },
      options: chartOptions({ horizontal: true, unit: 'M DWT' })
    });

    // Selecting a segment dims the other bars and opens its route detail, so
    // the chart and the panel below always describe the same thing.
    const detail = root.querySelector('#shipping-fleet-detail');
    const cards = [...root.querySelectorAll('[data-shipping-kpi]')];
    const fleetSeg = window.location.pathname.split('/')[2] || '';
    let selected = rows.some(row => row.ship_type === fleetSeg) ? fleetSeg : null;

    const applySelection = () => {
      cards.forEach(card => card.classList.toggle('is-active', card.dataset.shippingKpi === selected));
      detail.innerHTML = selected ? fleetSegmentDetail(data, selected) : '';

      if (chart) {
        chart.data.datasets[0].backgroundColor = rows.map(row => {
          const base = SHIP_TYPE_COLORS[row.ship_type] || SHIP_TYPE_COLORS.other;
          return !selected || row.ship_type === selected ? base : 'rgba(100, 116, 139, 0.28)';
        });
        chart.update('none');
      }
      root.querySelectorAll('tr[data-ship-type]').forEach(tr => {
        tr.style.background = selected && tr.dataset.shipType === selected ? 'rgba(56,189,248,0.10)' : '';
      });
    };

    const select = shipType => {
      selected = selected === shipType ? null : shipType;
      applySelection();
      shipSyncUrl('shipping_fleet', selected ? [selected] : []);
      if (selected) detail.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    };

    if (selected) applySelection();

    cards.forEach(card => {
      const run = () => select(card.dataset.shippingKpi);
      card.addEventListener('click', run);
      card.addEventListener('keydown', event => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); run(); }
      });
    });

    bindPopovers(root);
  };

  const formatTeuRange = (min, max) => {
    if (!finite(min) || !finite(max)) return '—';
    const thousands = value => `${formatNumber(value / 1000, Number.isInteger(Math.round(value) / 1000) ? 0 : 1)}K`;
    const low = thousands(min);
    const high = thousands(max);
    return low === high ? `${low} TEU` : `${low}–${high} TEU`;
  };

  // Render-only: ship counts and TEU come from the engine's
  // detour_comparison.options[].weekly_service_loop, never derived here.
  const capeLoopRows = (data, chokepointId) => data.ui.routes.flatMap(route => {
    const option = asArray(route.operational_profile?.detour_comparison?.options)
      .find(item => item.weekly_service_loop && asArray(item.bypassed_chokepoint_ids).includes(chokepointId));
    return option ? [{ route, option, loop: option.weekly_service_loop }] : [];
  });

  const renderCapeLoopPanel = (data, chokepointId) => {
    const rows = capeLoopRows(data, chokepointId);
    if (!rows.length) return '';
    return panel('CONTAINER SERVICE LOOP', '우회 시 컨테이너 서비스 (TEU)', `
      ${table(
        ['항로·선형', { label: '왕복 주기', align: 'right' }, { label: '필요 선박', align: 'right' }, { label: '추가 투입 선복', align: 'right' }, { label: '증선 없을 때 주간 공급', align: 'right' }],
        rows.map(({ route, option, loop }) => `<tr>
          <td style="font-weight:500;color:#f1f5f9">${escapeHtml(route.name_ko || route.id)}<br><small style="color:#64748b">${escapeHtml(route.vessel_class_ko || '—')} · ${formatReferenceSize(route.reference_size)}</small></td>
          <td style="text-align:right">${formatNumber(route.operational_profile?.normal?.cycle_days_round_trip, 1)}일 → ${formatNumber(option.cycle_days_round_trip, 1)}일<br><small style="color:#94a3b8">${escapeHtml(option.label_ko || '')}${option.status === 'conditional_geometry_only' ? ' · <span style="color:#fbbf24">조건부</span>' : ''}</small></td>
          <td style="text-align:right;font-weight:600">${formatNumber(loop.baseline_ships)}척 → ${formatNumber(loop.rerouted_ships)}척<br><small style="color:#fbbf24">+${formatNumber(loop.additional_ships)}척</small></td>
          <td style="text-align:right">${loop.additional_ships > 0 ? formatTeuRange(loop.additional_nominal_teu_min, loop.additional_nominal_teu_max) : '증선 불필요'}</td>
          <td style="text-align:right">${formatTeuRange(loop.fixed_fleet_weekly_teu_min, loop.fixed_fleet_weekly_teu_max)}<br><small style="color:#f87171">${formatPct(loop.fixed_fleet_weekly_capacity_change_pct, 1)} · ${formatNumber(loop.fixed_fleet_sailing_interval_days, 1)}일마다 출항</small></td>
        </tr>`).join('')
      )}
      <p class="shipping-note">주 1회 출항하는 정기 서비스 1개 기준입니다. 주간 공급을 유지하려면 늘어난 주기만큼 선박을 더 넣어야 하고(추가 투입 선복 = 늘린 척수 × 대표 선형 TEU), 늘리지 않으면 같은 선박이 더 긴 루프를 돌아 출항 간격이 벌어집니다. ${escapeHtml(rows[0].loop.warning_ko || '')}</p>`,
      badge('모델 추정', 'estimated', '선박 척수 × 대표 선형 공칭 TEU'));
  };

  // Scenario order is the engine's (mild -> base -> stress); colours follow it.
  const CASCADE_COLORS = ['#94a3b8', '#38bdf8', '#fbbf24'];

  // Only where the Cape detour applies (Suez / Bab el-Mandeb): the engine's
  // cascade is the full Red Sea closure case.
  const cascadeApplies = (data, chokepointId) => !!data.container_cascade
    && capeLoopRows(data, chokepointId).some(({ option }) => option.id === 'cape_good_hope');

  const renderCascadePanel = (data, chokepointId) => {
    if (!cascadeApplies(data, chokepointId)) return '';
    const cascade = data.container_cascade;
    const scenarios = asArray(cascade.scenarios);
    const local = asArray(cascade.donor_trades).find(row => row.is_local);
    return panel('LINER CAPACITY CASCADE', '정기선 선복은 어디서 빠지나', `
      <p class="cascade-headline" data-cascade-headline></p>
      <div class="cascade-controls">
        <div class="shipping-observed-window-controls" role="group" aria-label="시나리오">
          ${scenarios.map((row, i) => `<button type="button" data-cascade-scenario="${escapeHtml(row.id)}" aria-pressed="${row.id === 'base'}"><span class="shipping-color-dot" style="background:${CASCADE_COLORS[i % CASCADE_COLORS.length]}"></span>${escapeHtml(row.label_ko)}</button>`).join('')}
        </div>
        <div class="cascade-time">
          <button type="button" class="shipping-secondary-control" data-cascade-play aria-label="재생">▶</button>
          <input type="range" min="0" max="${asArray(scenarios[0]?.months).length - 1}" value="2" step="1" data-cascade-month aria-label="봉쇄 후 개월">
          <strong data-cascade-month-label></strong>
        </div>
      </div>
      <div class="cascade-map-wrap" data-cascade-map><p class="shipping-empty">지도를 불러오는 중…</p></div>
      <div class="cascade-sources" data-cascade-sources></div>
      <p class="shipping-note"><button type="button" class="shipping-link-button" data-shipping-view="shipping_bunker_cascade">이 흐름으로 연료(벙커) 수요가 어떻게 바뀌는지 보기 →</button></p>
      ${table(
        ['시나리오', { label: '다른 항로에서 빼 온 선복 (정점)', align: 'right' }, { label: '역내 아시아 선복 (정점)', align: 'right' }, { label: '원상복구', align: 'right' }],
        scenarios.map((row, index) => `<tr>
          <td><span class="shipping-color-dot" style="background:${CASCADE_COLORS[index % CASCADE_COLORS.length]}"></span>${escapeHtml(row.label_ko)}<br><small style="color:#64748b">${escapeHtml(row.description_ko)}</small></td>
          <td style="text-align:right">${formatTeuShort(row.peak_pulled_teu)}<br><small style="color:#64748b">${formatNumber(row.peak_month)}개월 차</small></td>
          <td style="text-align:right;font-weight:600" class="negative-text">${formatPct(row.peak_intra_asia_capacity_change_pct, 1)}<br><small style="color:#64748b">${formatTeuShort(row.peak_intra_asia_pulled_teu)} 감소</small></td>
          <td style="text-align:right">${row.recovery_month === null ? `${formatNumber(asArray(row.months).length - 1)}개월 넘음` : `${formatNumber(row.recovery_month)}개월 후`}</td>
        </tr>`).join('')
      )}
      <details class="cascade-details">
        <summary>역내 아시아 선복 추이와 2024 홍해 사태 검증</summary>
        <div class="shipping-chart-wrap" style="margin-top:12px"><canvas id="shipping-cascade-chart" role="img" aria-label="시나리오별 역내 아시아 선복 변화"></canvas></div>
        <div data-cascade-backtest></div>
      </details>
      <details class="cascade-details">
        <summary>계산 근거 — 우회로 더 필요한 선복과 앵커 값</summary>
        <div class="shipping-kpi-grid" style="margin-top:12px">
          ${kpi('우회로 더 필요한 선복', formatTeuShort(cascade.total_additional_teu), `세계 선대 ${formatPct(cascade.total_additional_share_of_fleet_pct, 1)}`)}
          ${kpi('유휴선 즉시 투입', formatTeuShort(cascade.idle_fleet_teu), '추정 앵커')}
          ${kpi('신조선 인도 (월)', formatTeuShort(cascade.monthly_delivery_teu), '차출분을 대체하는 속도')}
          ${kpi('역내 아시아 투입', formatTeuShort(local?.deployed_teu), '로컬 해운 기준선')}
        </div>
        ${table(
          ['영향 항로', { label: '투입 선복', align: 'right' }, { label: '우회 시 필요 증가', align: 'right' }, { label: '추가 필요', align: 'right' }],
          asArray(cascade.affected_trades).map(row => `<tr>
            <td>${escapeHtml(row.name_ko)}${row.assumption_note_ko ? `<br><small style="color:#64748b">${escapeHtml(row.assumption_note_ko)}</small>` : ''}</td>
            <td style="text-align:right">${formatTeuShort(row.deployed_teu)}</td>
            <td style="text-align:right">+${formatNumber(row.detour_increase_pct, 1)}%<br><small style="color:#64748b">${row.increase_basis === 'engine_detour_comparison' ? '엔진 우회 계산' : '가정'}</small></td>
            <td style="text-align:right;font-weight:600">${formatTeuShort(row.additional_teu)}</td>
          </tr>`).join('')
        )}
        <p class="shipping-note">${escapeHtml(cascade.status_note_ko || '')} ${escapeHtml(cascade.warning_ko || '')}</p>
      </details>
      <p class="shipping-note">우회하면 같은 화물을 실어 나르는 데 배가 더 필요합니다. 그 부족분을 <strong>유휴선 → 새로 인도되는 배 → 다른 항로에서 빼 온 배</strong> 순서로 메웁니다. 다른 항로에서는 투입 선복에 비례해 빼 오고, 스트레스 시나리오만 역내 아시아에서 더 많이 빼 옵니다. 역내 항로는 대형선이 빠지면 중소형선이 연쇄 이동해 피더 용선료·역내 운임이 함께 오르기 쉽습니다. 지도의 선 굵기는 항로에 투입된 선복(TEU)이고 경로는 대표 항만 사이 바닷길입니다.</p>`,
      badge('시나리오 추정', 'estimated', '일부 원문 확인 앵커 + 배분 가정'));
  };

  // ------------------------------------------------------------ cascade map
  const CASCADE_LANES_URL = '/public/data/cascade_lanes_v1.json';
  let cascadeLanesPromise = null;
  const loadCascadeLanes = () => {
    cascadeLanesPromise = cascadeLanesPromise || fetch(CASCADE_LANES_URL, { cache: 'no-cache' })
      .then(response => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); })
      .catch(error => { cascadeLanesPromise = null; throw error; });
    return cascadeLanesPromise;
  };
  // Pacific-centred: Europe on the left, the US west coast at 240E on the right.
  const CMAP = { W: 960, H: 430, lon0: -25, lon1: 250, lat0: -45, lat1: 66 };
  const cX = lon => (lon - CMAP.lon0) / (CMAP.lon1 - CMAP.lon0) * CMAP.W;
  const cY = lat => (CMAP.lat1 - lat) / (CMAP.lat1 - CMAP.lat0) * CMAP.H;
  const cShift = lon => lon < -30 ? lon + 360 : lon;
  const cPt = ([lon, lat]) => `${cX(lon).toFixed(1)},${cY(lat).toFixed(1)}`;
  const CASCADE_SOURCE_COLORS = { idle: '#94a3b8', deliveries: '#34d399', transpacific: '#a78bfa', intra_asia: '#fbbf24', other_trades: '#f472b6' };
  const cascadeWidth = teu => 1.2 + 9 * Math.sqrt(Math.max(0, teu) / 6e6);

  const cascadeLand = geo => asArray(geo?.features).filter(f => f.id !== 'ATA').map(feature => {
    const ring = r => {
      const pts = r.map(([lo, la]) => [cShift(lo), la]);
      if (!pts.some(([lo, la]) => lo > CMAP.lon0 - 20 && lo < CMAP.lon1 + 20 && la > CMAP.lat0 - 20)) return '';
      return 'M' + pts.map(cPt).join('L') + 'Z';
    };
    const g = feature.geometry || {};
    return g.type === 'Polygon' ? g.coordinates.map(ring).join('')
      : g.type === 'MultiPolygon' ? g.coordinates.map(p => p.map(ring).join('')).join('') : '';
  }).join('');

  const renderCascadeMap = ({ cascade, lanes, landPath, scenario, month }) => {
    const row = asArray(scenario.months)[month] || {};
    const peakGap = Math.max(1, ...asArray(scenario.months).map(m => m.demand_gap_teu));
    const ramp = row.demand_gap_teu / peakGap;
    const closed = month > 0;
    const affected = Object.fromEntries(asArray(cascade.affected_trades).map(t => [t.id, t]));
    const donors = Object.fromEntries(asArray(cascade.donor_trades).map(d => [d.id, d]));
    const pulled = row.pulled_by_donor_teu || {};
    const remaining = id => (donors[id]?.deployed_teu || 0) - (pulled[id] || 0);
    const changePct = id => donors[id]?.deployed_teu ? -(pulled[id] || 0) / donors[id].deployed_teu * 100 : 0;
    const intraLanes = asArray(lanes.lanes).filter(l => l.role === 'donor:intra_asia');
    const label = (l, text, cls = '', color = '') => {
      const p = l.path[Math.floor(l.path.length / 2)];
      return `<text x="${cX(p[0]).toFixed(1)}" y="${(cY(p[1]) - 8).toFixed(1)}" class="cascade-lane-label ${cls}"${color ? ` style="fill:${color}"` : ''}>${escapeHtml(text)}</text>`;
    };
    const paths = asArray(lanes.lanes).map(l => {
      const d = 'M' + l.path.map(cPt).join('L');
      const trade = l.id.replace(/_(suez|cape)$/, '');
      if (l.role === 'affected_normal') {
        const teu = affected[trade]?.deployed_teu || 0;
        return closed
          ? `<path d="${d}" fill="none" stroke="#f87171" stroke-width="1.6" stroke-dasharray="5 5" opacity="0.8"><title>${escapeHtml(`${affected[trade]?.name_ko || trade} 수에즈 경유 — 봉쇄`)}</title></path>`
          : `<path d="${d}" fill="none" stroke="#38bdf8" stroke-width="${cascadeWidth(teu).toFixed(1)}" opacity="0.85"><title>${escapeHtml(`${affected[trade]?.name_ko || trade} 수에즈 경유 ${formatTeuShort(teu)}`)}</title></path>`;
      }
      if (l.role === 'affected_detour') {
        if (!closed) return '';
        const t = affected[trade] || {};
        const teu = (t.deployed_teu || 0) + (t.additional_teu || 0) * ramp;
        return `<path d="${d}" fill="none" stroke="#38bdf8" stroke-width="${cascadeWidth(teu).toFixed(1)}" opacity="0.9"><title>${escapeHtml(`${t.name_ko || trade} 희망봉 우회 ${formatTeuShort(teu)} (추가 ${formatTeuShort((t.additional_teu || 0) * ramp)})`)}</title></path>`;
      }
      if (l.role === 'donor:transpacific') {
        const teu = remaining('transpacific');
        return `<path d="${d}" fill="none" stroke="${CASCADE_SOURCE_COLORS.transpacific}" stroke-width="${cascadeWidth(teu).toFixed(1)}" opacity="0.85"><title>${escapeHtml(`태평양 횡단 ${formatTeuShort(teu)} (${formatPct(changePct('transpacific'), 1)})`)}</title></path>`
          + label(l, `태평양 ${formatPct(changePct('transpacific'), 1)}`, '', CASCADE_SOURCE_COLORS.transpacific);
      }
      if (l.role === 'donor:intra_asia') {
        const teu = remaining('intra_asia') / Math.max(1, intraLanes.length);
        return `<path d="${d}" fill="none" stroke="${CASCADE_SOURCE_COLORS.intra_asia}" stroke-width="${cascadeWidth(teu * 2).toFixed(1)}" opacity="0.85"><title>${escapeHtml(`역내 아시아 (대표 항로) ${formatPct(changePct('intra_asia'), 1)}`)}</title></path>`;
      }
      return '';
    }).join('');
    const cape = asArray(lanes.lanes).find(l => l.id === 'asia_north_europe_cape');
    const intraLabel = intraLanes[1];
    const ports = asArray(lanes.ports).map(p => `<circle cx="${cX(cShift(p.coordinates[0])).toFixed(1)}" cy="${cY(p.coordinates[1]).toFixed(1)}" r="3" fill="#e2e8f0"><title>${escapeHtml(p.name_ko)}</title></circle>`).join('');
    const suezX = cX(32.5), suezY = cY(30);
    return `<svg viewBox="0 0 ${CMAP.W} ${CMAP.H}" class="cascade-map-svg" role="img" aria-label="봉쇄 ${month}개월 차 선복 이동">
      <rect width="${CMAP.W}" height="${CMAP.H}" fill="#0b1220" />
      <path d="${landPath}" fill="#1e293b" stroke="#334155" stroke-width="0.5" />
      ${paths}${ports}
      ${closed ? `<g><circle cx="${suezX.toFixed(1)}" cy="${suezY.toFixed(1)}" r="9" fill="none" stroke="#f87171" stroke-width="2" /><text x="${(suezX + 12).toFixed(1)}" y="${(suezY - 8).toFixed(1)}" class="cascade-lane-label is-closed">수에즈 봉쇄</text></g>` : ''}
      ${closed && cape ? label(cape, `희망봉 우회 +${formatTeuShort(asArray(cascade.affected_trades).reduce((s, t) => s + (t.additional_teu || 0), 0) * ramp)}`, 'is-detour') : ''}
      ${intraLabel ? label(intraLabel, `역내 ${formatPct(changePct('intra_asia'), 1)}`, '', CASCADE_SOURCE_COLORS.intra_asia) : ''}
      <text x="${(CMAP.W - 10).toFixed(1)}" y="${(CMAP.H - 12).toFixed(1)}" text-anchor="end" class="cascade-lane-label" style="fill:${CASCADE_SOURCE_COLORS.other_trades}">기타 항로(대서양·남미·아프리카 등) ${formatPct(changePct('other_trades'), 1)}</text>
    </svg>`;
  };

  const renderCascadeSources = (scenario, month) => {
    const row = asArray(scenario.months)[month] || {};
    const pulled = row.pulled_by_donor_teu || {};
    const parts = [
      ['idle', '유휴선', row.idle_used_teu],
      ['deliveries', '새로 인도된 배', row.deliveries_used_teu],
      ['transpacific', '태평양 항로에서', pulled.transpacific],
      ['intra_asia', '역내 아시아에서', pulled.intra_asia],
      ['other_trades', '기타 항로에서', pulled.other_trades]
    ].filter(([, , v]) => finite(v) && v > 0);
    const total = row.demand_gap_teu || 0;
    if (!total) return '<p class="shipping-note">0개월 차: 아직 우회가 시작되지 않았습니다.</p>';
    return `<div class="cascade-bar" role="img" aria-label="부족분을 메운 출처">${parts.map(([key, name, v]) =>
      `<span style="width:${(v / total * 100).toFixed(2)}%;background:${CASCADE_SOURCE_COLORS[key]}" title="${escapeHtml(`${name} ${formatTeuShort(v)}`)}"></span>`).join('')}</div>
      <div class="mix-legend">${parts.map(([key, name, v]) => `<span><i style="background:${CASCADE_SOURCE_COLORS[key]}"></i>${escapeHtml(name)} ${formatTeuShort(v)} (${formatPct(v / total * 100, 0)})</span>`).join('')}</div>`;
  };

  const cascadeHeadline = (cascade, scenario, month) => {
    const row = asArray(scenario.months)[month] || {};
    const local = asArray(cascade.donor_trades).find(d => d.is_local);
    const recovery = scenario.recovery_month === null ? '비교 기간 안에 회복되지 않습니다' : `${formatNumber(scenario.recovery_month)}개월 뒤 원상 복구됩니다`;
    return `<strong>${escapeHtml(scenario.label_ko)} 시나리오, 봉쇄 ${formatNumber(month)}개월 차:</strong>
      우회로 선복 ${formatTeuShort(row.demand_gap_teu)}가 더 필요하고, 그중 ${formatTeuShort(row.pulled_from_other_trades_teu)}를 다른 항로에서 빼 옵니다.
      역내 아시아 선복은 ${formatPct(row.intra_asia_capacity_change_pct, 1)} (${formatTeuShort(local?.deployed_teu)} 중 ${formatTeuShort(row.intra_asia_pulled_teu)}).
      정점은 ${formatNumber(scenario.peak_month)}개월 차 ${formatPct(scenario.peak_intra_asia_capacity_change_pct, 1)}이고, ${recovery}.`;
  };

  const bindCascadeMap = (pane, data) => {
    const mapSlot = pane.querySelector('[data-cascade-map]');
    if (!mapSlot) return;
    const cascade = data.container_cascade;
    const scenarios = asArray(cascade.scenarios);
    let scenario = scenarios.find(s => s.id === 'base') || scenarios[0];
    const slider = pane.querySelector('[data-cascade-month]');
    const playButton = pane.querySelector('[data-cascade-play]');
    let timer = null;
    let land = '';
    let lanes = null;
    const draw = () => {
      if (!mapSlot.isConnected) { clearInterval(timer); return; }
      const month = Number(slider.value);
      pane.querySelector('[data-cascade-month-label]').textContent = `${month}개월 차`;
      pane.querySelector('[data-cascade-headline]').innerHTML = cascadeHeadline(cascade, scenario, month);
      pane.querySelector('[data-cascade-sources]').innerHTML = renderCascadeSources(scenario, month);
      pane.querySelectorAll('[data-cascade-scenario]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.cascadeScenario === scenario.id)));
      if (lanes) mapSlot.innerHTML = renderCascadeMap({ cascade, lanes, landPath: land, scenario, month });
    };
    const stop = () => { clearInterval(timer); timer = null; playButton.textContent = '▶'; playButton.setAttribute('aria-label', '재생'); };
    playButton.addEventListener('click', () => {
      if (timer) { stop(); return; }
      if (Number(slider.value) >= Number(slider.max)) slider.value = '0';
      playButton.textContent = '❚❚';
      playButton.setAttribute('aria-label', '멈춤');
      timer = setInterval(() => {
        if (!mapSlot.isConnected) { stop(); return; }
        if (Number(slider.value) >= Number(slider.max)) { stop(); return; }
        slider.value = String(Number(slider.value) + 1);
        draw();
      }, 700);
    });
    slider.addEventListener('input', () => { stop(); draw(); });
    pane.querySelectorAll('[data-cascade-scenario]').forEach(b => b.addEventListener('click', () => {
      scenario = scenarios.find(s => s.id === b.dataset.cascadeScenario) || scenario;
      draw();
    }));
    draw();
    Promise.all([loadCascadeLanes(), loadWorldGeo().catch(() => null)]).then(([lanesData, geo]) => {
      lanes = lanesData;
      land = cascadeLand(geo);
      draw();
    }).catch(() => {
      if (mapSlot.isConnected) mapSlot.innerHTML = '<p class="shipping-empty">항로 지도 자료를 불러오지 못했습니다. 아래 막대와 표는 그대로 볼 수 있습니다.</p>';
    });
  };

  const bindCascadeChart = (root, data, chokepointId) => {
    if (!cascadeApplies(data, chokepointId)) return;
    const scenarios = asArray(data.container_cascade.scenarios);
    const options = lineChartOptions(value => formatPct(value, 1), { formatTick: value => `${formatNumber(value, 0)}%` });
    options.scales.y.beginAtZero = false;
    options.scales.y.title = { display: true, text: '역내 아시아 선복 변화', color: INK.secondary };
    createChart(root, 'shipping-cascade-chart', {
      type: 'line',
      data: {
        labels: asArray(scenarios[0]?.months).map(row => `${row.month}개월`),
        datasets: scenarios.map((row, index) => solidLine(
          row.label_ko,
          asArray(row.months).map(point => point.intra_asia_capacity_change_pct),
          CASCADE_COLORS[index % CASCADE_COLORS.length]
        ))
      },
      options
    });
  };

  // 2024 Red Sea backtest (intra_asia_backtest.yml): the observed intra-Asia
  // path, drift removed, drawn over the scenarios. Absent file = no overlay.
  const BACKTEST_URL = '/public/data/intra_asia_backtest_v1.json';
  let backtestPromise = null;
  const loadBacktest = () => {
    backtestPromise = backtestPromise || fetch(BACKTEST_URL, { cache: 'no-cache' })
      .then(response => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); })
      .catch(error => { backtestPromise = null; throw error; });
    return backtestPromise;
  };

  const attachBacktest = pane => {
    const slot = pane.querySelector('[data-cascade-backtest]');
    if (!slot) return;
    loadBacktest().then(backtest => {
      const head = backtest?.headline;
      if (!head || !slot.isConnected) return;
      const chart = typeof Chart !== 'undefined' ? Chart.getChart(pane.querySelector('#shipping-cascade-chart')) : null;
      if (chart) {
        const byMonth = new Map(asArray(head.path).map(p => [p.month_after, p.excess_pct]));
        chart.data.datasets.push({
          ...dashedLine('2024 실제 (관측)', chart.data.labels.map((_, i) => byMonth.get(i) ?? null), '#f472b6'),
          pointRadius: 2
        });
        chart.update();
      }
      const s = head.summary || {};
      const best = [...asArray(head.model_comparison)].filter(c => finite(c.rmse_pct_points)).sort((a, b) => a.rmse_pct_points - b.rmse_pct_points)[0];
      slot.innerHTML = `
        <div class="shipping-callout"><strong>2024 홍해 사태와 비교:</strong>
          ${head.method === 'difference_in_differences'
            ? `역내 아시아 컨테이너 기항을 ${escapeHtml(head.control?.name_ko || '대조군')}과 같은 달끼리 비교한 차이(사건 전 평균 차이 ${formatNumber(head.baseline_drift_pct, 1)}%p를 뺀 값)는`
            : `역내 아시아 컨테이너 기항(사건 전 추세 ${formatNumber(head.baseline_drift_pct, 1)}%를 뺀 변화)은`}
          ${finite(s.trough_pct) ? `${formatNumber(s.trough_month_after)}개월 차에 ${formatPct(s.trough_pct, 1)}까지` : '뚜렷한 저점 없이'}
          ${s.recovered_month_after === null || s.recovered_month_after === undefined ? '움직였고 비교 기간 안에 ±1%p로 돌아오지 않았습니다' : `움직였다가 ${formatNumber(s.recovered_month_after)}개월 차에 ±1%p 안으로 돌아왔습니다`}.
          ${best ? `모델 시나리오 중에는 <strong>${escapeHtml(best.label_ko || best.scenario_id)}</strong>이 가장 가깝습니다(첫 12개월 오차 ${formatNumber(best.rmse_pct_points, 1)}%p).` : ''}
        </div>
        ${table(['시나리오', { label: '모델 정점', align: 'right' }, { label: '모델 복구', align: 'right' }, { label: '관측과의 오차 (12개월)', align: 'right' }],
          asArray(head.model_comparison).map(c => `<tr${best && c.scenario_id === best.scenario_id ? ' class="is-selected"' : ''}>
            <td>${escapeHtml(c.label_ko || c.scenario_id)}</td>
            <td style="text-align:right">${formatPct(c.peak_pct, 1)} · ${formatNumber(c.peak_month_after)}개월 차</td>
            <td style="text-align:right">${c.recovery_month_after === null ? '범위 밖' : `${formatNumber(c.recovery_month_after)}개월 후`}</td>
            <td style="text-align:right;font-weight:600">${finite(c.rmse_pct_points) ? `${formatNumber(c.rmse_pct_points, 1)}%p` : '—'}</td>
          </tr>`).join(''))}
        <p class="shipping-note">${escapeHtml(backtest.method_ko || '')} ${escapeHtml(backtest.event?.note_ko || '')} 분홍 점선이 실제 관측입니다(0개월 = ${escapeHtml(backtest.event?.start_month || '')}). 12개월 뒤부터는 전년 대비의 기준 자체가 사건 기간이라 비교하지 않습니다.</p>`;
    }).catch(() => { /* no backtest yet: the scenarios stand alone */ });
  };

  // Step ④: the detour's extra bunker fuel (engine, EMSA MRV burn rates) priced
  // with the regulation-cost calculator. The engine decides the fuel and the EU
  // scope; this only multiplies by the reader's EUA price.
  const fuelCostRows = (data, chokepointId) => capeLoopRows(data, chokepointId).filter(({ option }) => option.detour_fuel);
  const FUEL_COST_YEARS = [2025, 2026, 2030, 2035];
  const formatEur = value => finite(value) ? `€${formatNumber(value)}` : '—';
  const formatEurRange = (low, high) => {
    if (!finite(low) || !finite(high)) return '—';
    const m = value => `€${formatNumber(value / 1e6, value >= 1e7 ? 0 : 1)}M`;
    return high >= 1e6 ? `${m(low)}–${m(high)}` : `${formatEur(low)}–${formatEur(high)}`;
  };
  const formatTonneRange = (low, high) => `${formatNumber(low)}–${formatNumber(high)}t`;

  const renderFuelCostInto = (data, mount, chokepointId) => {
    const rows = fuelCostRows(data, chokepointId);
    const regcost = window.ShippingRegCost;
    const fueleu = window.ShippingFuelEU?.engine;
    if (!rows.length) {
      mount.innerHTML = '<p class="shipping-empty">EMSA MRV 연료 분포가 아직 수집되지 않았습니다.</p>';
      return;
    }
    if (!regcost?.engine || !fueleu) {
      mount.innerHTML = '<div class="shipping-error"><strong>규제 비용 계산 모듈을 불러오지 못했습니다.</strong></div>';
      return;
    }
    const profile = data.container_fuel_profile;
    mount.innerHTML = '<p class="shipping-empty">풀링 가격을 불러오는 중…</p>';
    regcost.loadMarket().catch(() => null).then(market => {
      if (!mount.isConnected) return;
      const top = market?.prices?.latest_topbar;
      const poolPrice = finite(top?.value_eur_per_tco2e) ? top.value_eur_per_tco2e : null;
      mount.innerHTML = panel('DETOUR FUEL & CARBON', '우회로 더 태우는 연료와 규제 비용', `
        <form class="regcost-form" data-fuelcost-form>
          <label>보고연도<select name="year">${FUEL_COST_YEARS.map(y => `<option value="${y}"${y === 2026 ? ' selected' : ''}>${y}</option>`).join('')}</select></label>
          <label>EUA 가격 (€/t, 가정값)<input name="eua" type="number" min="0" step="1" value="${regcost.DEFAULT_EUA_EUR}"></label>
          <label>FuelEU 풀링 가격 (€/tCO2e)<input name="pool" type="number" min="0" step="1" value="${poolPrice ?? ''}"></label>
        </form>
        <div data-fuelcost-result></div>
        <p class="shipping-note">추가 연료 = 왕복 추가 해상일 × 컨테이너선 하루 연료(EMSA MRV ${escapeHtml(String(profile?.reporting_year ?? '—'))}년, ${formatNumber(profile?.ships)}척 분포의 중앙값~대형선 분위). 연료는 HFO로 두고, 비용은 「규제 비용 한눈에」 계산기와 같은 식(EU ETS + FuelEU)입니다. EU를 오가는 항차는 배출의 50%만 대상이고, EU에 기항하지 않는 항로는 규제 비용이 없습니다. 벙커 연료비 자체는 포함하지 않습니다. ${escapeHtml(rows[0].option.detour_fuel.warning_ko || '')}</p>`,
        badge('모델 추정', 'estimated', 'MRV 연료 분포 × 우회 일수, 가격은 가정값'));
      const form = mount.querySelector('[data-fuelcost-form]');
      const result = mount.querySelector('[data-fuelcost-result]');
      const update = () => {
        const f = new FormData(form);
        const base = { year: Number(f.get('year')), fuel: 'hfo', euaPrice: Number(f.get('eua')), poolPrice: Number(f.get('pool')) };
        const cost = (fuel, tonnes) => fuel.eu_regulation_scope && tonnes > 0
          ? regcost.engine.voyageCost(fueleu, { ...base, tonnes, scope: fuel.eu_regulation_scope }).total_eur
          : null;
        try {
          result.innerHTML = table(
            ['항로·선형', { label: '추가 해상일 (왕복)', align: 'right' }, { label: '추가 연료 (항차)', align: 'right' }, { label: '규제 비용 (항차)', align: 'right' }, { label: '주 1회 루프 연간', align: 'right' }],
            rows.map(({ route, option }) => {
              const fuel = option.detour_fuel;
              const regulated = !!fuel.eu_regulation_scope;
              const voyage = [cost(fuel, fuel.extra_fuel_t_round_trip_low), cost(fuel, fuel.extra_fuel_t_round_trip_high)];
              const year = [cost(fuel, fuel.extra_fuel_t_weekly_loop_year_low), cost(fuel, fuel.extra_fuel_t_weekly_loop_year_high)];
              return `<tr>
                <td style="font-weight:500;color:#f1f5f9">${escapeHtml(route.name_ko || route.id)}<br><small style="color:#64748b">${escapeHtml(route.vessel_class_ko || '—')} · ${escapeHtml(option.label_ko || '')}</small></td>
                <td style="text-align:right">+${formatNumber(fuel.extra_sea_days_round_trip, 1)}일</td>
                <td style="text-align:right">${formatTonneRange(fuel.extra_fuel_t_round_trip_low, fuel.extra_fuel_t_round_trip_high)}<br><small style="color:#64748b">하루 ${formatNumber(fuel.fuel_per_sea_day_low)}–${formatNumber(fuel.fuel_per_sea_day_high)}t (p50–${escapeHtml(fuel.size_proxy_quantile)})</small></td>
                <td style="text-align:right;font-weight:600">${regulated ? formatEurRange(...voyage) : '<span style="color:#64748b">EU 규제 대상 아님</span>'}<br><small style="color:#64748b">${regulated ? (fuel.eu_regulation_scope === 'extra_eu' ? 'EU 출·입항 (50%)' : 'EU 역내 (100%)') : ''}</small></td>
                <td style="text-align:right">${formatTonneRange(fuel.extra_fuel_t_weekly_loop_year_low, fuel.extra_fuel_t_weekly_loop_year_high)}<br><small style="color:#fbbf24">${regulated ? formatEurRange(...year) : ''}</small></td>
              </tr>`;
            }).join('')
          );
        } catch (error) {
          result.innerHTML = `<p class="shipping-empty">${escapeHtml(error.message)}</p>`;
        }
      };
      form.addEventListener('input', update);
      update();
    });
  };

  const renderRoutes = (data, root) => {
    const contractTabs = asArray(data.ui_delivery_contract?.views?.route_service?.tabs);
    const tabs = contractTabs.length ? contractTabs : ['all', 'container', 'dry_bulk', 'tanker'];
    const tabLabels = { all: '전체', container: '컨테이너선', dry_bulk: '벌크선', tanker: '유조선' };
    const chokepointNames = new Map(data.ui.chokepoints.map(point => [point.id, point.name_ko]));
    const routesSeg = window.location.pathname.split('/')[2] || '';
    let activeType = tabs.includes(routesSeg) ? routesSeg : 'all';
    let routeChart = null;

    const draw = () => {
      if (routeChart) {
        routeChart.destroy();
        activeCharts = activeCharts.filter(chart => chart !== routeChart);
      }
      const routes = [...data.ui.routes]
        .filter(route => activeType === 'all' || route.ship_type === activeType)
        .sort((a, b) => (b.baseline?.baseline_required_dwt || 0) - (a.baseline?.baseline_required_dwt || 0));
      const top = routes.slice(0, 12);
      const observedCount = routes.filter(route => statusMeta(route.input_status)[1] === 'observed').length;
      const tabMarkup = `<div class="shipping-tabs" role="tablist">${tabs.map(type => `
        <button class="shipping-tab${type === activeType ? ' active' : ''}" data-route-ship-type="${escapeHtml(type)}" role="tab" aria-selected="${type === activeType}">
          ${escapeHtml(tabLabels[type] || type)}
        </button>`).join('')}</div>`;

      const body = `
        <div class="shipping-callout warning"><strong>현재 선박 위치가 아닙니다.</strong> 연간 화물 흐름을 유지하기 위해 항로에 계속 배치되어야 하는 DWT-equivalent 서비스 선복량입니다.</div>
        ${tabMarkup}
        <div class="shipping-kpi-grid">
          ${kpi('선택 항로', `${formatNumber(routes.length)}개`, `${tabLabels[activeType] || activeType} 운항 서비스`)}
          ${kpi('관측 기반 입력', `${formatNumber(observedCount)}개`, '나머지는 배분·확장 추정')}
          ${kpi('최대 필요 선복량', formatDwtWithTeu(top[0]?.baseline?.baseline_required_dwt, top[0]?.ship_type), escapeHtml(top[0]?.name_ko || '—'))}
        </div>
        ${panel('ROUTE SERVICE CAPACITY', `${tabLabels[activeType] || activeType} 필요 선복량`, '<div class="shipping-chart-wrap tall"><canvas id="shipping-routes-chart"></canvas></div>', badge('모델 추정', 'estimated'))}
        ${panel('SERVICE DETAIL', '정상·우회 운항 조건', table(
          ['항로', '선종·선형', { label: '정상 편도', align: 'right' }, { label: '우회 시 추가', align: 'right' }, { label: '필요 DWT', align: 'right' }, '입력 성격'],
          routes.map(route => {
            const baseline = route.baseline || {};
            const normal = route.operational_profile?.normal || {};
            const alternatives = asArray(route.operational_profile?.chokepoint_alternatives)
              .filter(item => item.reroute_available && finite(item.reroute_extra_days_one_way));
            // #1115: build_snapshot owns detour_comparison; render-only. Falls back
            // to the older chokepoint_alternatives list when the field is absent.
            const comparison = asArray(route.operational_profile?.detour_comparison?.options);
            const detour = comparison.length
              ? comparison.map(option => {
                  const via = asArray(option.bypassed_chokepoint_ids).map(id => chokepointNames.get(id) || id).join('·');
                  const needs = asArray(option.requires_open_chokepoint_ids).map(id => chokepointNames.get(id) || id).join('·');
                  const title = escapeHtml([option.warning_ko, needs ? `${needs} 통과 필요` : ''].filter(Boolean).join(' · '));
                  if (option.status === 'no_same_port_sea_detour') {
                    const blocked = option.blocking_chokepoint_id ? (chokepointNames.get(option.blocking_chokepoint_id) || option.blocking_chokepoint_id) : via;
                    return `<span title="${title}">${blocked ? `${escapeHtml(blocked)} 봉쇄 시 ` : ''}해상 우회 없음</span>`;
                  }
                  const conditional = option.status === 'conditional_geometry_only' ? ' <small style="color:#fbbf24">조건부</small>' : '';
                  const loop = option.weekly_service_loop;
                  const loopLine = !loop ? '' : loop.additional_ships > 0
                    ? `<br>주간 서비스 ${formatNumber(loop.baseline_ships)}→${formatNumber(loop.rerouted_ships)}척 (+${formatNumber(loop.additional_ships)}척 · ${formatTeuRange(loop.additional_nominal_teu_min, loop.additional_nominal_teu_max)})`
                    : `<br>주간 서비스 ${formatNumber(loop.baseline_ships)}척 그대로 (증선 불필요)`;
                  return `<span title="${title}">${escapeHtml(via ? `${via} 대신 ${option.label_ko || ''}` : option.label_ko || '')}${conditional}<br><small style="color:#94a3b8">+${formatNumber(option.additional_nm_one_way, 0)}해리 · 편도 +${formatNumber(option.additional_sailing_days_one_way, 1)}일 · 왕복 +${formatNumber(option.additional_cycle_days_round_trip, 1)}일<br>추가 ${formatDwtWithTeu(option.additional_required_dwt, route.ship_type)} (${finite(option.additional_required_dwt_pct) ? `+${formatNumber(option.additional_required_dwt_pct, 1)}%` : '—'})${loopLine}</small></span>`;
                }).join('<br>')
              : alternatives.length
                ? alternatives.map(item => `${escapeHtml(chokepointNames.get(item.chokepoint_id) || item.chokepoint_id)} +${formatNumber(item.reroute_extra_days_one_way, 1)}일`).join('<br>')
                : '대체항로 없음·비대상';
            const [label, tier, note] = statusMeta(route.input_status);
            return `<tr>
              <td style="font-weight:500;color:#f1f5f9">${escapeHtml(route.name_ko || route.id)}</td>
              <td>${escapeHtml(SHIP_TYPE_LABELS[route.ship_type] || route.ship_type)}<br><small style="color:#64748b">${escapeHtml(route.vessel_class_ko || '—')} · ${formatReferenceSize(route.reference_size)}</small></td>
              <td style="text-align:right">${formatNumber(normal.sea_days_one_way, 1)}일<br><small style="color:#64748b">왕복주기 ${formatNumber(normal.cycle_days_round_trip, 1)}일</small></td>
              <td style="text-align:right">${detour}</td>
              <td style="text-align:right;font-weight:600">${formatDwtWithTeu(baseline.baseline_required_dwt, route.ship_type)}</td>
              <td>${badge(label, tier, note)}</td>
            </tr>`;
          }).join('')
        ))}
        <p class="shipping-note">운항기간은 설정된 거리·서비스 속도로 계산한 항로 수준 가정이며, 선사 스케줄이나 실제 기항 일정이 아닙니다. 우회 시 추가 DWT는 노출 물량만 우회한다는 모델상 서비스 전체 증가분이며, 실시간 가용 선대나 초크포인트 시뮬레이터 결과가 아닙니다. '조건부'는 거리 가정만 있는 경로(흘수·공급 가능성 미검증)입니다.</p>`;

      root.innerHTML = pageShell('shipping_routes', body, data);
      routeChart = createChart(root, 'shipping-routes-chart', {
        type: 'bar',
        data: {
          labels: top.map(route => (route.name_ko || route.id).replace(' → ', '→')),
          datasets: [{
            label: '필요 선복량',
            data: top.map(route => (route.baseline?.baseline_required_dwt || 0) / 1e6),
            backgroundColor: top.map(route => SHIP_TYPE_COLORS[route.ship_type] || SHIP_TYPE_COLORS.other),
            borderRadius: 5,
            borderSkipped: false,
            barThickness: 16
          }]
        },
        options: chartOptions({ horizontal: true, unit: 'M DWT' })
      });
      root.querySelectorAll('[data-route-ship-type]').forEach(button => {
        button.addEventListener('click', () => {
          activeType = button.dataset.routeShipType;
          shipSyncUrl('shipping_routes', activeType === 'all' ? [] : [activeType]);
          draw();
        });
      });
      // Ship-type filtering replaces the page shell, so restore the top-level
      // shipping view listeners on the newly rendered buttons as well.
      bindTabs(root);
    };
    draw();
  };

  // ------------------------------------------- official cargo & reconstruction
  //
  // Render-only. official_cargo.py and hormuz_reconstruction.py own every
  // number: nothing here converts barrels, mixes publishers or periods,
  // computes a transit probability, or fills a missing value.

  const safeUrl = url => (/^https:\/\//i.test(String(url || '')) ? String(url) : '');
  const sourceLink = (url, label = '원문 ↗') => safeUrl(url)
    ? `<a class="shipping-source-link" href="${escapeHtml(safeUrl(url))}" target="_blank" rel="noopener">${escapeHtml(label)}</a>`
    : '';

  const SOURCE_STATUS = {
    fetched: ['최신 수집', 'observed'],
    cached_fallback: ['직전 정상값 유지', 'estimated'],
    cached_offline: ['저장본', 'neutral'],
    unavailable: ['수집 실패', 'neutral'],
    not_fetched: ['미수집', 'neutral'],
    reference_link_only: ['링크만 제공', 'neutral']
  };
  const sourceStatusBadge = status => {
    const [label, tier] = SOURCE_STATUS[status] || ['상태 미상', 'neutral'];
    return badge(label, tier, String(status || ''));
  };

  // SUMED must stay in the title: EIA's Suez oil figure includes the pipeline.
  const GEOGRAPHY_LABELS = {
    strait_of_hormuz: '호르무즈 해협',
    suez_canal_and_sumed_pipeline: '수에즈+SUMED',
    suez_canal: '수에즈 운하 단독',
    strait_of_bab_el_mandeb: '바브엘만데브 해협'
  };

  // Display scaling only (4,900,000 b/d → 490만 배럴/일); LNG keeps its unit.
  const formatOfficialValue = (value, unit) => {
    if (!finite(value)) return '—';
    const number = Number(value);
    if (unit === 'barrels_per_day') {
      return number >= 1e4 ? `${formatNumber(number / 1e4, 0)}만 배럴/일` : `${formatNumber(number)} 배럴/일`;
    }
    if (unit === 'billion_cubic_feet_per_day') return `${formatNumber(number, 1)} Bcf/일`;
    return `${formatNumber(number, 1)} ${escapeHtml(unit || '')}`;
  };

  const officialCard = card => `
    <article class="shipping-kpi">
      <span class="shipping-kpi-label">${escapeHtml(card.publisher || '기관')} · ${escapeHtml(GEOGRAPHY_LABELS[card.geography_scope] || card.geography_scope || '')}</span>
      <strong>${finite(card.value) ? formatOfficialValue(card.value, card.unit) : '미보고'}</strong>
      <small>${escapeHtml(card.display_label_ko || card.label_ko || '')}</small>
      ${card.year_ago ? `<small>1년 전(${escapeHtml(card.year_ago.period)}) ${formatOfficialValue(card.year_ago.value, card.unit)}${finite(card.year_ago.change_pct) ? ` → ${Number(card.year_ago.change_pct) > 0 ? '+' : ''}${formatPct(card.year_ago.change_pct, 0)}` : ''}</small>` : ''}
      <small>${escapeHtml(card.period_start || '')} ~ ${escapeHtml(card.period_end || '')} · 발표 ${escapeHtml(card.source_published_at || '—')}</small>
      ${card.license ? `<small>라이선스 ${escapeHtml(card.license)}</small>` : ''}
      <small>${sourceStatusBadge(card.source_status)} ${sourceLink(card.source_url)}</small>
    </article>`;

  const cardNotes = cards => {
    const warnings = [...new Set(cards.map(card => card.warning_ko).filter(Boolean))];
    const attributions = [...new Set(cards.map(card => card.attribution).filter(Boolean))];
    return `${warnings.map(text => `<p class="shipping-note">${escapeHtml(text)}</p>`).join('')}
      ${attributions.map(text => `<p class="shipping-note" style="overflow-wrap:anywhere">${escapeHtml(text)}</p>`).join('')}`;
  };

  const OIL_SERIES = [
    ['total_oil', '석유 전체', '#38bdf8'],
    ['crude_condensate', '원유+콘덴세이트', '#818cf8'],
    ['petroleum_products', '석유제품', '#fbbf24']
  ];
  const FREQUENCY_LABELS = { quarterly: '분기', monthly: '월' };

  const LNG_COLOR = '#f472b6';
  const QUARTER_LABELS = ['1분기', '2분기', '3분기', '4분기'];
  const MONTH_LABELS = Array.from({ length: 12 }, (_, index) => `${index + 1}월`);

  // One chart per publisher/frequency/unit. Period means sit on a calendar
  // axis (quarter or month) with the latest year solid and the year before
  // dashed; a period nobody published stays a gap, never a zero. This is a
  // separate chart from the daily AIS lines, so the two are never mixed.
  const eiaQuarterly = rows => {
    const eia = rows.filter(row => row.publisher === 'EIA' && row.frequency === 'quarterly');
    return {
      oil: eia.filter(row => row.unit === 'barrels_per_day' && OIL_SERIES.some(([key]) => key === row.cargo_category)),
      lng: eia.filter(row => row.cargo_category === 'lng' && row.unit === 'billion_cubic_feet_per_day')
    };
  };

  const periodSlot = (start, frequency) => {
    const month = Number(String(start).slice(5, 7));
    return frequency === 'quarterly' ? Math.floor((month - 1) / 3) : month - 1;
  };

  const overlayChartData = (seriesList, frequency, scale = 1) => {
    const labels = frequency === 'quarterly' ? QUARTER_LABELS : MONTH_LABELS;
    const years = [...new Set(seriesList.flatMap(item => item.points)
      .filter(point => finite(point.value)).map(point => String(point.period_start).slice(0, 4)))].sort();
    const current = years[years.length - 1] || null;
    const prior = years.length > 1 ? years[years.length - 2] : null;
    const valuesFor = (points, year) => labels.map((_, index) => {
      const hit = points.find(point => String(point.period_start).slice(0, 4) === year && periodSlot(point.period_start, frequency) === index);
      return hit && finite(hit.value) ? Number(hit.value) / scale : null;
    });
    const datasets = seriesList.flatMap(item => [
      current && { ...solidLine(`${item.label} ${current}`, valuesFor(item.points, current), item.color), borderWidth: item.width || 2, pointRadius: 3 },
      prior && { ...dashedLine(`${item.label} ${prior}`, valuesFor(item.points, prior), item.color), pointRadius: 2 }
    ].filter(Boolean));
    return { labels, datasets, current, prior };
  };

  const overlayChart = (mount, canvasId, seriesList, frequency, { scale = 1, formatValue, formatTick }) => {
    const { labels, datasets } = overlayChartData(seriesList, frequency, scale);
    if (!datasets.some(dataset => dataset.data.some(value => value !== null))) return null;
    return createChart(mount, canvasId, {
      type: 'line',
      data: { labels, datasets },
      options: lineChartOptions(formatValue, { formatTick })
    });
  };

  const formatManBarrels = value => `${formatNumber(value, 0)}만 배럴/일`;
  const formatBcf = value => `${formatNumber(value, 1)} Bcf/일`;

  const publicationPeriod = row => {
    const quarter = /^([1-4])Q(\d{2})$/.exec(String(row?.period || ''));
    return quarter ? `20${quarter[2]}년 ${quarter[1]}분기` : String(row?.period || row?.period_start || '기간 미상');
  };

  const publishedOfficialRows = official => [...new Map([
    ...asArray(official?.reported_series),
    ...asArray(official?.reference_cards),
    ...asArray(official?.supplementary_reference_cards)
  ].map(row => [row.id || [row.publisher, row.frequency, row.geography_scope, row.cargo_category, row.period_start].join(':'), row])).values()];

  // Select a published value, not a new estimate. Sources and periods stay on
  // every row; an unavailable recent period never becomes a synthetic zero.
  const latestOfficialCargo = (point, category = 'total_oil') => publishedOfficialRows(point.officialCargo)
    .filter(row => row.cargo_category === category && row.unit === (category === 'lng' ? 'billion_cubic_feet_per_day' : 'barrels_per_day') && finite(row.value) && row.status !== 'not_reported')
    .sort((a, b) => String(b.period_end || b.period_start || '').localeCompare(String(a.period_end || a.period_start || '')))[0] || null;

  // Every reported point for one category, oldest first, for a sparkline —
  // `latestOfficialCargo` only keeps the newest point for the headline.
  const officialSeriesForCategory = (point, category) => publishedOfficialRows(point.officialCargo)
    .filter(row => row.cargo_category === category && row.unit === (category === 'lng' ? 'billion_cubic_feet_per_day' : 'barrels_per_day') && finite(row.value) && row.status !== 'not_reported')
    .sort((a, b) => String(a.period_end || a.period_start || '').localeCompare(String(b.period_end || b.period_start || '')));

  // 기간 표기. Every value on this screen covers a period, never an instant, so
  // the period is spelled out next to it: "2026년 3분기 평균 (7~9월)" for a
  // publication, "2026.12.21~12.27" for an AIS window.
  const dotDate = value => String(value || '').slice(0, 10).replace(/-/g, '.');
  const dotRange = (start, end) => !start || !end ? dotDate(end || start)
    : `${dotDate(start)}~${String(start).slice(0, 4) === String(end).slice(0, 4) ? dotDate(end).slice(5) : dotDate(end)}`;
  const officialPeriodName = row => {
    const half = /^([12])H(\d{2})$/.exec(String(row?.period || ''));
    if (half) return `20${half[2]}년 ${half[1] === '1' ? '상' : '하'}반기`;
    const month = /^(\d{4})-(\d{2})$/.exec(String(row?.period || ''));
    return month ? `${month[1]}년 ${Number(month[2])}월` : publicationPeriod(row);
  };
  const officialPeriodText = row => {
    const [from, to] = [row?.period_start, row?.period_end].map(day => Number(String(day || '').slice(5, 7)));
    return `${officialPeriodName(row)} 평균${from && to && from !== to ? ` (${from}~${to}월)` : ''}`;
  };

  const COMMODITY_OVERVIEW_SERIES = [
    ['crude_condensate', '원유+콘덴세이트', OIL_SERIES.find(([key]) => key === 'crude_condensate')[2]],
    ['petroleum_products', '석유제품', OIL_SERIES.find(([key]) => key === 'petroleum_products')[2]],
    ['lng', 'LNG', LNG_COLOR]
  ];

  // No chokepoint publishes a real TEU count, so the container tile turns AIS
  // cargo tonnes into boxes with the engine's container_teu_conversion
  // .cargo_tonnes_per_teu (cargo weight per loaded box - not dwt_per_teu,
  // which is vessel deadweight per slot). It stays labelled as a conversion.
  const formatTeu = value => {
    if (!finite(value)) return '—';
    const number = Number(value);
    if (number >= 1e6) return `${(number / 1e6).toFixed(2)}M TEU`;
    if (number >= 1e3) return `${(number / 1e3).toFixed(1)}K TEU`;
    return `${formatNumber(number)} TEU`;
  };

  // Hormuz/Suez/Bab el-Mandeb only: the three straits with a published
  // commodity monitor. Container has no official figure, so it rides along
  // as an AIS-estimated tile only once at least one official tile exists —
  // elsewhere it belongs in the AIS tab, not duplicated here.
  // `points` is one entry per published period (or AIS day), each carrying its own
  // period; a period the publisher left blank stays a gap, never an
  // interpolated value.
  const commodityOverviewTiles = point => {
    const tiles = COMMODITY_OVERVIEW_SERIES.map(([key, label, color]) => {
      const series = officialSeriesForCategory(point, key);
      if (!series.length) return null;
      const latest = series[series.length - 1];
      const order = row => String(row.period_end || row.period_start || '');
      const unreported = publishedOfficialRows(point.officialCargo)
        .filter(row => row.cargo_category === key && row.unit === latest.unit && row.publisher === latest.publisher
          && row.frequency === latest.frequency && (row.status === 'not_reported' || !finite(row.value)));
      const later = unreported.filter(row => order(row) > order(latest)).sort((a, b) => order(a).localeCompare(order(b)));
      const rows = [...series, ...unreported.filter(row => order(row) > order(series[0]) && order(row) < order(latest))]
        .sort((a, b) => order(a).localeCompare(order(b)));
      return {
        key, label, color, official: true, badgeLabel: '추정',
        value: formatOfficialValue(latest.value, latest.unit),
        period: officialPeriodText(latest),
        note: `${escapeHtml(latest.publisher)} 발표 · 기간 하루 평균${later.length ? ` · ${escapeHtml(officialPeriodName(later[later.length - 1]))}까지 이후 값은 미보고` : ''}`,
        start: officialPeriodName(series[0]), end: officialPeriodName(latest),
        points: rows.map(row => {
          const reported = finite(row.value) && row.status !== 'not_reported';
          return {
            value: reported ? Number(row.value) : null,
            period: `${officialPeriodText(row)} · ${row.publisher}`,
            text: reported ? formatOfficialValue(row.value, row.unit) : '미보고'
          };
        })
      };
    }).filter(Boolean);
    if (!tiles.length) return tiles;
    const containerMetric = point.live?.metrics?.container;
    const history = asArray(point.live?.metric_histories?.container?.history).filter(row => row?.date);
    if (containerMetric && history.filter(row => finite(row.value)).length > 1) {
      const perTeu = containerCargoTonnesPerTeu;
      const tonnes = containerMetric.current_7d_mean_estimated_trade_tonnes;
      const recent = history.slice(-90);
      // The engine's own window where it publishes one; else the same trailing 7 days.
      const current = asArray(trafficSummaryOf(point)?.ship_types).find(row => row.metric_key === 'container')?.current;
      const window7 = current?.start_date && current?.end_date
        ? [current.start_date, current.end_date] : [history[Math.max(0, history.length - 7)].date, history[history.length - 1].date];
      // Older snapshots without the engine factor fall back to tonnes.
      const format = value => `${perTeu ? formatTeu(Number(value) / perTeu) : formatTonnes(value)}/일`;
      tiles.push({
        key: 'container', label: '컨테이너', color: SHIP_TYPE_COLORS.container, unit: perTeu ? 'teu' : 'tonnes',
        official: false, badgeLabel: perTeu ? '환산 추정' : '추정',
        value: finite(tonnes) ? format(tonnes) : '—',
        period: `${dotRange(...window7)} · 최근 7일 평균`,
        note: perTeu
          ? `AIS 추정 화물중량 ÷ 평균 ${formatNumber(perTeu, 1)}t/TEU 환산 · 실측 TEU 아님 · 추세선은 하루 값`
          : 'AIS 포착 추정 화물중량 · 추세선은 하루 값',
        start: dotDate(recent[0].date), end: dotDate(recent[recent.length - 1].date),
        points: recent.map(row => ({
          value: finite(row.value) ? Number(row.value) / (perTeu || 1) : null,
          period: `${dotDate(row.date)} 하루`,
          text: finite(row.value) ? format(row.value) : '자료 없음'
        }))
      });
    }
    return tiles;
  };

  const SPARK_HINT = '점에 마우스를 올리거나 누르면 기간과 값이 나옵니다';

  // A row of boxes so all commodities are visible without a tab click; the
  // 공식 물량 tab still holds the full chart with period labels and sources.
  const renderCommodityOverview = point => {
    const tiles = commodityOverviewTiles(point);
    if (!tiles.length) return '';
    return `
      <section class="shipping-commodity-overview" aria-label="품목별 추정 물동량 한눈에 보기">
        <div class="shipping-kpi-grid">
          ${tiles.map(tile => `
            <article class="shipping-kpi has-sparkline">
              <span class="shipping-kpi-label">${escapeHtml(tile.label)} ${badge(tile.badgeLabel, 'estimated')}</span>
              <strong>${tile.value}</strong>
              <span class="shipping-kpi-period">${escapeHtml(tile.period)}</span>
              <div class="shipping-kpi-spark"><canvas id="shipping-commodity-spark-${tile.key}" role="img" aria-label="${escapeHtml(`${tile.label} 추세, ${tile.start}부터 ${tile.end}까지`)}"></canvas></div>
              <div class="shipping-kpi-spark-axis"><span>${escapeHtml(tile.start)}</span>${tile.start === tile.end ? '' : `<span>${escapeHtml(tile.end)}</span>`}</div>
              <div class="shipping-kpi-spark-readout" data-spark-readout="${tile.key}" aria-live="polite">${SPARK_HINT}</div>
              <small>${tile.note}</small>
            </article>`).join('')}
        </div>
        <p class="shipping-note">원유·석유제품·LNG는 기관이 발표한 기간(분기 등)의 하루 평균이고${tiles.some(tile => !tile.official) ? ', 컨테이너는 선박 위치 신호(AIS)로 추정한 최근 7일 평균입니다. 기간과 만드는 방법이 달라 서로 바로 비교할 수 없습니다.' : '입니다.'} 발표값의 점 사이 선은 이어 그린 것일 뿐 중간 날짜의 값이 아닙니다.</p>
      </section>`;
  };

  const bindCommodityOverview = (mount, point) => {
    commodityOverviewTiles(point).forEach(tile => {
      const readout = mount.querySelector(`[data-spark-readout="${tile.key}"]`);
      createChart(mount, `shipping-commodity-spark-${tile.key}`, {
        type: 'line',
        data: {
          labels: tile.points.map(item => item.period),
          datasets: [{
            data: tile.points.map(item => item.value), borderColor: tile.color, backgroundColor: tile.color,
            borderWidth: 2, pointRadius: tile.official ? 3 : 0, pointHoverRadius: 5, pointHitRadius: 6, tension: 0, spanGaps: false
          }]
        },
        options: {
          responsive: true, maintainAspectRatio: false, animation: false,
          layout: { padding: 6 },
          // No mouseout: on a phone the browser sends one right after a tap and
          // wiped the reading. The last picked point stays shown.
          events: ['mousemove', 'click', 'touchstart', 'touchmove'],
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { display: false },
            // A 42px canvas clips a drawn tooltip, so the picked point is
            // written in the line under the chart instead.
            tooltip: {
              enabled: false,
              external: ({ tooltip }) => {
                if (!readout) return;
                const item = tooltip.opacity ? tile.points[tooltip.dataPoints?.[0]?.dataIndex] : null;
                readout.textContent = item ? `${item.period}: ${item.text}` : SPARK_HINT;
                readout.classList.toggle('is-picked', Boolean(item));
              }
            }
          },
          scales: { x: { display: false }, y: { display: false } }
        }
      });
    });
  };

  const officialVolumeChartData = (rows, category) => {
    const unit = category === 'lng' ? 'billion_cubic_feet_per_day' : 'barrels_per_day';
    const scale = category === 'lng' ? 1 : 1e4;
    const selected = rows.filter(row => row.cargo_category === category && row.unit === unit && row.period_start);
    const dates = [...new Set(selected.map(row => row.period_start))].sort();
    const labels = dates.map(date => {
      const atDate = selected.filter(row => row.period_start === date);
      return new Set(atDate.map(row => row.frequency)).size === 1 ? publicationPeriod(atDate[0]) : date.slice(0, 7);
    });
    const groups = new Map();
    selected.forEach(row => {
      const key = [row.publisher, row.frequency, row.unit, row.geography_scope].join(':');
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(row);
    });
    const datasets = [...groups.values()].map((group, index) => {
      const first = group[0];
      const values = dates.map(date => group.find(row => row.period_start === date) || null);
      const color = first.publisher === 'EIA' ? '#38bdf8' : TREND_COLORS[(index + 2) % TREND_COLORS.length];
      return {
        ...solidLine(`${first.publisher} · ${FREQUENCY_LABELS[first.frequency] || first.frequency} 평균`,
          values.map(row => row && finite(row.value) && row.status !== 'not_reported' ? Number(row.value) / scale : null), color),
        tension: 0,
        spanGaps: false,
        showLine: values.filter(row => row && finite(row.value) && row.status !== 'not_reported').length > 1,
        pointRadius: first.frequency === 'monthly' ? 6 : 4,
        pointStyle: first.frequency === 'monthly' ? 'rectRot' : 'circle',
        publishedRows: values
      };
    });
    return { labels, datasets, unit };
  };

  const renderCompactOfficialCargo = (point, mount) => {
    const rows = publishedOfficialRows(point.officialCargo);
    const categories = [...OIL_SERIES.map(([key, label]) => [key, label]), ['lng', 'LNG']]
      .filter(([key]) => rows.some(row => row.cargo_category === key && finite(row.value)));
    if (!categories.length) {
      mount.innerHTML = '<p class="shipping-note">연결된 공식 품목별 물량이 없습니다. 아래 AIS 통항 추정량을 참고하세요.</p>';
      return;
    }
    let category = categories[0][0];
    let chart = null;
    mount.innerHTML = `
      <div class="shipping-observed-window-controls" role="group" aria-label="공식 물량 품목 선택">
        ${categories.map(([key, label]) => `<button type="button" data-official-category="${key}" aria-pressed="${key === category}">${escapeHtml(label)}</button>`).join('')}
      </div>
      <div data-official-volume-result aria-live="polite"></div>
      <div class="shipping-chart-wrap"><canvas id="shipping-official-volume-chart" aria-label="공식 발표 기간별 일평균 물량 시계열" role="img"></canvas></div>
      <p class="shipping-note">각 점은 발표 기간의 일평균입니다. 기관별 계열은 따로 표시하며, 일별 실측으로 보간하지 않습니다.</p>`;
    const draw = () => {
      mount.querySelectorAll('[data-official-category]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.officialCategory === category)));
      const latest = latestOfficialCargo(point, category);
      mount.querySelector('[data-official-volume-result]').innerHTML = latest ? definitionRows([
        [latest.label_ko || category, formatOfficialValue(latest.value, latest.unit)],
        ['기관 · 대상 기간', `${escapeHtml(latest.publisher)} · ${escapeHtml(publicationPeriod(latest))}`],
        ['집계 범위', escapeHtml(GEOGRAPHY_LABELS[latest.geography_scope] || latest.geography_scope || point.name_ko)],
        ['발표일 · 원문', `${formatDate(latest.source_published_at)} ${sourceLink(latest.source_url)}`]
      ]) : '';
      if (chart) { chart.destroy(); activeCharts = activeCharts.filter(item => item !== chart); }
      const config = officialVolumeChartData(rows, category);
      const formatter = category === 'lng' ? formatBcf : formatManBarrels;
      const options = lineChartOptions(formatter, { formatTick: value => formatNumber(value, category === 'lng' ? 1 : 0) });
      options.scales.y.title = { display: true, text: category === 'lng' ? 'Bcf/일' : '만 배럴/일', color: INK.secondary };
      options.scales.x.title = { display: true, text: '발표 대상 기간', color: INK.secondary };
      options.plugins.tooltip.callbacks.title = contexts => {
        const context = contexts[0];
        return publicationPeriod(context?.dataset?.publishedRows?.[context.dataIndex]);
      };
      options.plugins.tooltip.callbacks.label = context => {
        const row = context.dataset.publishedRows[context.dataIndex];
        return row ? `${row.publisher}: ${formatOfficialValue(row.value, row.unit)} · ${GEOGRAPHY_LABELS[row.geography_scope] || row.geography_scope}` : '미보고';
      };
      chart = createChart(mount, 'shipping-official-volume-chart', { type: 'line', data: { labels: config.labels, datasets: config.datasets }, options });
    };
    mount.querySelectorAll('[data-official-category]').forEach(button => button.addEventListener('click', () => {
      category = button.dataset.officialCategory;
      draw();
    }));
    draw();
  };

  const otherSeriesTable = rows => {
    // EIA quarterly oil and LNG are drawn above; the table keeps the rest.
    const others = rows.filter(row => !(row.publisher === 'EIA' && row.frequency === 'quarterly'));
    if (!others.length) return '';
    const body = [...others]
      .sort((a, b) => `${a.publisher}${a.cargo_category}${a.period_start}`.localeCompare(`${b.publisher}${b.cargo_category}${b.period_start}`))
      .map(row => `<tr>
        <td>${escapeHtml(row.publisher)} · ${escapeHtml(FREQUENCY_LABELS[row.frequency] || row.frequency || '')}</td>
        <td>${escapeHtml(GEOGRAPHY_LABELS[row.geography_scope] || row.geography_scope || '')}</td>
        <td>${escapeHtml(row.label_ko || row.cargo_category || '')}</td>
        <td>${escapeHtml(row.period || '')}</td>
        <td style="text-align:right">${formatOfficialValue(row.value, row.unit)}</td>
      </tr>`).join('');
    return table(['기관 · 주기', '범위', '품목', '기간', { label: '기간 일평균', align: 'right' }], body)
      .replace('class="shipping-table"', 'class="shipping-table compact-table"');
  };

  const renderTransitAssessment = assessment => {
    const refs = asArray(assessment?.advisory_references);
    return `
      ${definitionRows([
        ['통항 성공확률', '산출하지 않음'],
        ['보험 인수 가능 여부', '확인 불가'],
        ['경보 출처 상태', sourceStatusBadge(assessment?.advisory_source_status)]
      ])}
      ${refs.length ? definitionRows(refs.map(ref => [ref.title || '공식 경보', sourceLink(ref.source_url)])) : '<p class="shipping-note">연결된 공식 경보 원문이 없습니다.</p>'}
      ${assessment?.warning_ko ? `<p class="shipping-note">${escapeHtml(assessment.warning_ko)}</p>` : ''}`;
  };

  // #1113 / #1122 render-only. official_cargo.py and hormuz_annual_outlook.py
  // own every number; nothing here recomputes, sums or converts to per-day.
  const formatPeriodTotal = (value, unit) => {
    if (!finite(value)) return '—';
    return unit === 'billion_cubic_feet'
      ? `${formatNumber(value, 1)} 십억 ft³`
      : `${formatNumber(Number(value) / 1e8, 2)}억 배럴`;
  };
  const formatDailyRate = (value, unit) => {
    if (!finite(value)) return '—';
    return unit === 'billion_cubic_feet_per_day' ? formatBcf(value) : formatManBarrels(Number(value) / 1e4);
  };
  const periodLabel = (start, end) => start && end ? `${formatDate(start)} ~ ${formatDate(end)}` : '—';
  const sourceLine = item => `<p class="shipping-note">${escapeHtml(item.publisher || 'EIA')} 발표 ${escapeHtml(item.source_published_at || '—')}${
    item.source_status && item.source_status !== 'fetched' ? ` · ${escapeHtml(item.source_status)}` : ''}${
    item.source_url ? ` · <a href="${escapeHtml(item.source_url)}" target="_blank" rel="noopener">원문 ↗</a>` : ''}${
    item.attribution ? ` · ${escapeHtml(item.attribution)}` : ''}</p>`;

  const renderCumulativeCards = official => {
    const cards = asArray(official?.cumulative_cards);
    if (!cards.length) return '';
    const rows = cards.flatMap(card => asArray(card.windows).map(win => {
      const comparable = win.comparison_status === 'comparable' && finite(win.change_pct);
      const missing = [...asArray(win.missing_quarter_starts), ...asArray(win.prior_missing_quarter_starts)];
      const change = comparable
        ? `${Number(win.change_pct) >= 0 ? '+' : ''}${formatNumber(win.change_pct, 1)}%`
        : `<small style="color:#64748b">${missing.length ? `미보고 분기 ${escapeHtml(missing.join(', '))}` : '비교 불가'}</small>`;
      return `<tr>
        <td style="font-weight:500;color:#f1f5f9">${escapeHtml(card.label_ko || card.cargo_category)}<br><small style="color:#64748b">${escapeHtml(GEOGRAPHY_LABELS[card.geography_scope] || card.geography_scope || '')}</small></td>
        <td>${escapeHtml(win.label_ko || win.kind)}<br><small style="color:#64748b">${periodLabel(win.period_start, win.period_end)}</small></td>
        <td style="text-align:right">${formatPeriodTotal(win.value, card.unit)}</td>
        <td style="text-align:right">${formatPeriodTotal(win.prior_value, card.unit)}<br><small style="color:#64748b">${periodLabel(win.prior_period_start, win.prior_period_end)}</small></td>
        <td style="text-align:right;font-weight:600">${change}</td>
      </tr>`;
    }));
    // Oil and LNG cards share the sentence; LNG appends its unit caveat. Keep
    // only notes that are not a prefix of a longer one.
    const unique = [...new Set(cards.map(card => card.warning_ko).filter(Boolean))];
    const warnings = unique.filter(text => !unique.some(other => other !== text && other.startsWith(text)));
    return `
      <p class="shipping-panel-kicker" style="margin-top:18px">EIA 분기 일평균 × 실제 일수 · 기간 누적과 같은 기간 전년 비교</p>
      ${table(['품목', '기간', { label: '누적', align: 'right' }, { label: '전년 동기', align: 'right' }, { label: '전년 대비', align: 'right' }], rows.join(''))}
      ${warnings.map(text => `<p class="shipping-note">${escapeHtml(text)}</p>`).join('')}
      ${sourceLine(cards[0])}`;
  };

  const OUTLOOK_STATUS_NOTE = {
    insufficient_reported_quarters: '중간 분기 미보고·중복으로 산출 보류',
    awaiting_second_quarter: '1분기만 발표돼 연간 시나리오 보류',
    past_year_awaiting_final_quarter: '지난 연도라 가정 전망을 표시하지 않음'
  };
  const renderHormuzAnnualOutlook = outlook => {
    if (!outlook || outlook.status === 'unavailable') return '';
    const cards = asArray(outlook.cards);
    if (!cards.length) return '';
    const body = cards.map(card => {
      const head = `<p class="shipping-panel-kicker" style="margin-top:12px">${escapeHtml(card.label_ko || card.cargo_category)} · ${escapeHtml(card.year)}년</p>`;
      if (card.status === 'full_year_institution_estimate') {
        return `${head}${definitionRows([['연간 기관 추정치 합계', formatPeriodTotal(card.full_year_institution_total, card.unit)],
          ['성격', '1~4분기 기관 발표치 합계 · 실측 아님']])}`;
      }
      if (card.status !== 'conditional_outlook') {
        return `${head}<p class="shipping-note">${escapeHtml(OUTLOOK_STATUS_NOTE[card.status] || card.status)}${
          asArray(card.missing_quarter_starts).length ? ` · 미보고 ${escapeHtml(card.missing_quarter_starts.join(', '))}` : ''}</p>`;
      }
      const rows = asArray(card.scenarios).map(sc => `<tr>
        <td style="font-weight:500;color:#f1f5f9">${escapeHtml(sc.label_ko || sc.id)}<br><small style="color:#64748b">기준 ${periodLabel(sc.reference_period_start, sc.reference_period_end)}</small></td>
        <td style="text-align:right">${formatDailyRate(sc.assumed_daily_rate, card.daily_rate_unit)}</td>
        <td style="text-align:right">${formatPeriodTotal(sc.unreported_period_estimate, card.unit)}</td>
        <td style="text-align:right;font-weight:600">${formatPeriodTotal(sc.annual_total, card.unit)}</td>
      </tr>`).join('');
      return `${head}
        ${definitionRows([
          [`발표 누적 (${periodLabel(card.period_start, card.published_period_end)})`, formatPeriodTotal(card.reported_cumulative, card.unit)],
          ['미발표 구간', `${formatDate(card.unreported_period_start)} ~ ${formatDate(card.period_end)} · ${formatNumber(card.unreported_days, 0)}일 (그중 경과 ${formatNumber(card.unreported_elapsed_days, 0)}일)`]
        ])}
        ${table(['가정', { label: '가정 일평균', align: 'right' }, { label: '미발표 구간', align: 'right' }, { label: '연간 합계', align: 'right' }], rows)}`;
    }).join('');
    return panel('ANNUAL CONDITIONAL SCENARIO', '호르무즈 연간 조건부 시나리오', `
      <div class="shipping-callout warning"><strong>EIA 전망이 아닙니다.</strong> 한 번의 EIA 발표에서 분기 일평균을 미발표 구간에 그대로 적용한 가정치이며, 두 행 사이는 신뢰구간이나 확률 범위가 아닙니다.</div>
      ${body}
      ${outlook.warning_ko ? `<p class="shipping-note">${escapeHtml(outlook.warning_ko)}</p>` : ''}
      ${sourceLine(outlook)}`, badge('가정 시나리오', 'estimated', '분기 일평균 × 미발표 일수'));
  };

  const renderOfficialCargo = (official, point) => {
    if (!official) return '';
    const cards = asArray(official.reference_cards);
    const supplementary = asArray(official.supplementary_reference_cards);
    const rows = asArray(official.reported_series);
    const { oil, lng } = eiaQuarterly(rows);
    const hasLng = lng.some(row => finite(row.value));
    const breakdownNote = official.commodity_breakdown_status === 'latest_sca_commodity_tonnes_not_connected'
      ? '<p class="shipping-note">수에즈운하청(SCA)의 최신 품목별 톤 통계는 아직 연결되지 않았습니다. 위 일별 그래프는 선종별 추정 교역량이며 품목별 실제 통계가 아닙니다.</p>'
      : '';
    const referenceBody = cards.length || supplementary.length ? `
      ${cards.length ? `<div class="shipping-kpi-grid">${cards.map(officialCard).join('')}</div>${cardNotes(cards)}` : ''}
      ${supplementary.length ? `
        <p class="shipping-panel-kicker" style="margin-top:18px">월간 보조 참고 · 분기 구성비와 섞지 않음</p>
        <div class="shipping-kpi-grid">${supplementary.map(officialCard).join('')}</div>
        ${cardNotes(supplementary)}` : ''}
      ${oil.length ? `
        <p class="shipping-panel-kicker" style="margin-top:18px">EIA 분기 일평균 · 석유 전체 = 원유+콘덴세이트 + 석유제품 · 실선 올해, 점선 전년</p>
        <div class="shipping-chart-wrap"><canvas id="shipping-official-series-chart"></canvas></div>` : ''}
      ${hasLng ? `
        <p class="shipping-panel-kicker" style="margin-top:18px">EIA 분기 일평균 · LNG (Bcf/일 · 석유와 단위가 달라 따로 그림)</p>
        <div class="shipping-chart-wrap" style="min-height:220px"><canvas id="shipping-official-lng-chart"></canvas></div>` : ''}
      ${renderCumulativeCards(official)}
      ${otherSeriesTable(rows)}
      ${definitionRows([
        ['일별 원유 통과량', '산출하지 않음 · 검증된 일별 품목 자료 없음'],
        ['일별 그래프', '위 선종별 AIS 기반 추정 교역량(톤) · 원유·제품 명세 아님']
      ])}
      ${breakdownNote}`
      : `<div class="shipping-callout warning"><strong>공식 화물 참고 자료 미수집.</strong> 위 일별 추정 교역량과 시뮬레이터는 그대로 동작합니다.</div>${breakdownNote}`;
    // Wide column first: the detail grid's narrow left third is sized for the
    // mini map and squeezes four reference cards into ~120px each.
    return `
      <div class="shipping-grid wide-first">
        ${panel('OFFICIAL CARGO REFERENCE', `${point.name_ko} 공식 화물 참고`, referenceBody, badge('기관 기간 평균', 'estimated', '특정 날짜의 실측값이 아님'))}
        ${panel('TRANSIT CONDITIONS', '통항 여건 확인', renderTransitAssessment(official.transit_assessment), badge('경보 원문', 'neutral'))}
      </div>`;
  };

  const TERM_STATUS = {
    qualified: ['자료 충족', 'observed'],
    unqualified_input: ['후보 있음 · 불충족', 'estimated'],
    missing_no_free_source: ['무료 자료 없음', 'neutral']
  };
  const INPUT_STATUS_LABELS = {
    reported: '보고됨', not_reported: '미보고', no_row: '행 없음', available: '수집됨', rejected: '사용 금지'
  };

  const renderLedger = mass => {
    const rows = asArray(mass?.terms).map(term => {
      const [label, tier] = TERM_STATUS[term.status] || ['상태 미상', 'neutral'];
      const sign = term.sign === 1 ? '+' : term.sign === -1 ? '−' : '대조';
      const candidates = asArray(term.candidates);
      return `<tr>
        <td><strong>${escapeHtml(term.label_ko)}</strong><br><small>${escapeHtml(term.required_ko || '')}</small></td>
        <td style="text-align:center">${sign}</td>
        <td>${badge(label, tier)}</td>
        <td>${candidates.length ? candidates.map(candidate => `<div><strong>${escapeHtml(candidate.source)}</strong> · ${escapeHtml(INPUT_STATUS_LABELS[candidate.input_status] || candidate.input_status || '')}<br><small>${escapeHtml(asArray(candidate.reason_labels_ko).join(' · '))}</small></div>`).join('') : '<small>무료 공개 후보 없음</small>'}</td>
        <td><small>${escapeHtml(term.unlock_ko || '')}</small></td>
      </tr>`;
    }).join('');
    return table(['항목', { label: '부호', align: 'center' }, '상태', '무료 후보 · 불충족 사유', '필요한 자료'], rows);
  };

  const ROUTE_TIER = { hormuz_only_seaborne: 'observed', bypass_capable: 'neutral', outside_strait: 'neutral' };

  const renderProducerExports = exports => {
    const months = asArray(exports?.months);
    if (!months.length) return '<div class="shipping-callout warning">JODI 산유국 원유 수출 자료를 아직 수집하지 못했습니다.</div>';
    const cell = point => point?.status === 'reported' ? formatNumber(point.value, 0)
      : point?.status === 'not_reported' ? '<small>미보고</small>' : '—';
    const rows = asArray(exports.producers).map(producer => `<tr>
      <td><strong>${escapeHtml(producer.name_ko)}</strong></td>
      <td>${badge(producer.route_class_label_ko, ROUTE_TIER[producer.route_class] || 'neutral', producer.route_note_ko)}</td>
      ${months.map(month => `<td style="text-align:right">${cell(asArray(producer.series).find(point => point.period === month))}</td>`).join('')}
    </tr>`).join('');
    const group = exports.hormuz_only_group || {};
    const groupRow = `<tr class="selected-row">
      <td colspan="2"><strong>${escapeHtml(group.label_ko || '')}</strong></td>
      ${months.map(month => {
        const entry = asArray(group.by_month).find(item => item.period === month) || {};
        return `<td style="text-align:right">${finite(entry.value) ? formatNumber(entry.value, 0)
          : `<small title="${escapeHtml(asArray(entry.missing_members).join(', '))} 미보고">미산출</small>`}</td>`;
      }).join('')}
    </tr>`;
    return `${table(['산유국', '수출로', ...months.map(month => ({ label: month, align: 'right' }))], rows + groupRow)}
      <p class="shipping-note">단위 천 배럴/일(월평균) · JODI CRUDEOIL 총수출. ${escapeHtml(exports.warning_ko || '')}</p>
      <p class="shipping-note">${escapeHtml(group.warning_ko || '')}</p>`;
  };

  const renderImporterReceipts = receipts => {
    const months = asArray(receipts?.months);
    const importers = asArray(receipts?.importers);
    const withRows = importers.filter(importer => asArray(importer.origins).length);
    const without = importers.filter(importer => !asArray(importer.origins).length);
    if (!withRows.length) return '<div class="shipping-callout warning">수입국 월간 원유 수입 행을 아직 받지 못했습니다.</div>';
    const rows = withRows.map(importer => asArray(importer.origins).map((origin, index) => `<tr>
      <td>${index === 0 ? `<strong>${escapeHtml(importer.name_ko)}</strong>` : ''}</td>
      <td>${escapeHtml(origin.name_ko)}</td>
      <td>${badge(origin.route_class_label_ko, ROUTE_TIER[origin.route_class] || 'neutral')}</td>
      ${months.map(month => {
        const point = asArray(origin.series).find(item => item.period === month);
        return `<td style="text-align:right">${finite(point?.value) ? formatNumber(point.value / 1000, 0) : '—'}</td>`;
      }).join('')}
    </tr>`).join('')).join('');
    return `${table(['수입국', '원산지', '수출로', ...months.map(month => ({ label: month, align: 'right' }))], rows)}
      <p class="shipping-note">단위 천 톤(순중량, 세관 월 기준) · UN Comtrade HS 2709. ${escapeHtml(receipts.warning_ko || '')}</p>
      ${without.length ? `<p class="shipping-note">${escapeHtml(without.map(importer => importer.name_ko).join('·'))}: 이 기간 월간 행 없음(미보고 또는 공개 지연).</p>` : ''}`;
  };

  const renderSarCoverage = sar => {
    if (!sar || !asArray(sar.acquisitions).length) {
      return '<div class="shipping-callout warning">Sentinel-1 촬영 메타데이터를 아직 받지 못했습니다.</div>';
    }
    const byDate = new Map(asArray(sar.acquisitions).map(row => [row.date, row]));
    const start = new Date(`${sar.window_start}T00:00:00Z`);
    const end = new Date(`${sar.window_end}T00:00:00Z`);
    const days = [];
    for (let day = new Date(start); day <= end && days.length < 62; day.setUTCDate(day.getUTCDate() + 1)) {
      days.push(day.toISOString().slice(0, 10));
    }
    const strip = days.map(day => {
      const row = byDate.get(day);
      const coverage = row ? Number(row.bbox_coverage_fraction) : 0;
      const title = row ? `${day} · 해협 상자 ${formatPct(coverage * 100, 0)} 촬영 · ${row.scene_count}장면` : `${day} · 촬영 없음`;
      return `<span title="${escapeHtml(title)}" style="height:18px;border-radius:3px;background:${row ? `rgba(56,189,248,${(0.25 + 0.75 * coverage).toFixed(2)})` : 'rgba(148,163,184,0.10)'}"></span>`;
    }).join('');
    return `
      <div role="img" aria-label="일별 Sentinel-1 촬영 커버리지" style="display:grid;grid-template-columns:repeat(${days.length},minmax(0,1fr));gap:2px;margin-bottom:12px">${strip}</div>
      ${definitionRows([
        ['관측 기간', `${escapeHtml(sar.window_start)} ~ ${escapeHtml(sar.window_end)}`],
        ['촬영일', `${formatNumber(sar.acquisition_dates)}일`],
        [`해협 상자 ${formatPct(Number(sar.full_coverage_threshold) * 100, 0)} 이상 촬영`, `${formatNumber(sar.full_coverage_dates)}일`],
        ['최대 촬영 공백', finite(sar.max_gap_days) ? `${formatNumber(sar.max_gap_days)}일` : '—'],
        ['최근 촬영일', escapeHtml(sar.latest_acquisition_date || '—')],
        ['선박 탐지·AIS 대조', '하지 않음']
      ])}
      <p class="shipping-note">${escapeHtml(sar.warning_ko || '')}</p>`;
  };

  const renderIdentifiability = recon => {
    const ident = recon.identifiability || {};
    return `
      <div class="shipping-formula-block"><span>설명용 식 · 계산하지 않음</span><strong>${escapeHtml(ident.formula || '')}</strong></div>
      ${definitionRows(asArray(ident.terms).map(term => [term.label_ko, `<span title="${escapeHtml(term.note_ko || '')}">${escapeHtml(term.note_ko || term.status || '')}</span>`]))}
      <p class="shipping-panel-kicker" style="margin-top:14px">쓰지 않는 지름길</p>
      ${definitionRows(asArray(recon.rejected_shortcuts).map(item => [item.label_ko, escapeHtml(item.reason_ko || '')]))}`;
  };

  const RECON_SOURCE_LABELS = { jodi: 'JODI-Oil', comtrade: 'UN Comtrade', sentinel1: 'Copernicus Sentinel-1' };

  const renderReconstruction = recon => {
    if (!recon) return '';
    const headline = recon.headline || {};
    const mass = recon.mass_balance || {};
    const computed = headline.status === 'computed_monthly_unexplained_range' && finite(headline.value);
    const blocking = asArray(headline.blocking_terms).length;
    const total = asArray(mass.terms).length;
    const headlineHtml = computed
      ? `<div class="shipping-callout info"><strong>${escapeHtml(headline.display_ko)}</strong> · ${escapeHtml(mass.period?.period || '')} · ${formatNumber(Number(headline.value) / 1e6, 1)}백만 배럴${headline.range ? ` (범위 ${formatNumber(Number(headline.range.low) / 1e6, 1)}–${formatNumber(Number(headline.range.high) / 1e6, 1)})` : ''}. ${escapeHtml(headline.warning_ko || '')}</div>`
      : `<div class="shipping-callout warning"><strong>${escapeHtml(headline.display_ko || '미포착 화물량: 자료 부족으로 미산출')}</strong> · ${escapeHtml(mass.period?.period || '기간 미정')} 월 원장 기준, 질량수지 ${formatNumber(total)}개 항 중 ${formatNumber(blocking)}개가 같은 경계·기간·품목의 배럴 자료로 채워지지 않았습니다. 빈 항을 0이나 추정 배수로 채우지 않습니다.</div>`;
    const sources = Object.entries(recon.sources || {}).map(([id, source]) => `
      <span>${escapeHtml(RECON_SOURCE_LABELS[id] || id)} ${sourceStatusBadge(source.status)} ${sourceLink(source.source_url, '출처')} ${sourceLink(source.terms_url, '이용조건')}</span>`).join(' · ');
    const attributions = Object.values(recon.sources || {}).map(source => source.attribution).filter(Boolean);
    return `
      ${panel('UNOBSERVED FLOW', '미포착 화물 역산 · 오만만 질량수지', `
        ${headlineHtml}
        <div class="shipping-formula-block" style="margin-top:14px"><span>${escapeHtml(mass.boundary?.label_ko || '')} · 기간 누적 배럴</span><strong>${escapeHtml(mass.equation_ko || '')}</strong></div>
        ${renderLedger(mass)}
        ${asArray(mass.rules_ko).map(rule => `<p class="shipping-note">${escapeHtml(rule)}</p>`).join('')}`,
        `<div class="shipping-panel-tools">${popover('recon-why', '왜 숫자가 없나', '식별 조건과 쓰지 않는 지름길', renderIdentifiability(recon))}${badge('식별 원장', 'neutral')}</div>`)}
      <div class="shipping-grid two-columns">
        ${panel('PRODUCER EXPORTS · JODI', '산유국 원유 수출 (월간 외부 검증)', renderProducerExports(recon.producer_exports), badge('국가 보고', 'observed'))}
        ${panel('SAR COVERAGE', 'Sentinel-1 촬영 커버리지', renderSarCoverage(recon.sar_coverage), badge('메타데이터', 'neutral'))}
      </div>
      ${panel('IMPORTER RECEIPTS · COMTRADE', '수입국 원유 수령 (지연 확인)', renderImporterReceipts(recon.importer_receipts), badge('세관 월 기준', 'observed'))}
      <p class="shipping-note">${sources}</p>
      ${attributions.map(text => `<p class="shipping-note" style="overflow-wrap:anywhere">${escapeHtml(text)}</p>`).join('')}`;
  };

  // Red Sea bypass of Hormuz. Threat events are a manual, source-cited log
  // whose status the engine expires; Yanbu figures are AIS estimates.
  const THREAT_STATUS = {
    recent_events_reported: ['최근 위협 보도', 'estimated'],
    no_recent_events_in_log: ['최근 기록 없음', 'neutral'],
    log_review_stale: ['기록 검토 필요', 'neutral']
  };
  const BYPASS_COLORS = { hormuz: '#f87171', bab_el_mandeb: '#fbbf24', suez: '#38bdf8' };

  const threatenedSegments = bypass => {
    if (bypass?.threat?.status !== 'recent_events_reported') return new Set();
    return new Set(asArray(bypass.threat.events).flatMap(event => asArray(event.affects)));
  };

  const bypassThreatensPoint = point => {
    const hit = threatenedSegments(point.bypass);
    return asArray(point.bypass?.route?.segments).some(segment => segment.chokepoint_id === point.id && hit.has(segment.id));
  };

  const renderBypass = (bypass, point) => {
    if (!bypass) return '';
    const route = bypass.route || {};
    const threat = bypass.threat || {};
    const events = asArray(threat.events);
    const hit = threatenedSegments(bypass);
    const segmentBadge = segment => {
      const threatened = hit.has(segment.id);
      const here = segment.chokepoint_id === point.id;
      return `<span class="shipping-badge ${threatened ? 'estimated' : here ? 'observed' : 'neutral'}">${escapeHtml(segment.label_ko)}${threatened ? ' · 위협 보도' : ''}</span>`;
    };
    const segments = asArray(route.segments);
    const arrow = '<span aria-hidden="true" style="color:#64748b">→</span>';
    const chain = `<div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:12px">
      ${segments.filter(segment => segment.type !== 'chokepoint').map(segmentBadge).join(arrow)}
      ${arrow}
      ${segments.filter(segment => segment.type === 'chokepoint').map(segmentBadge).join('<span style="color:#64748b">또는</span>')}
    </div>`;
    const facts = asArray(route.context_facts).map(fact => `<p class="shipping-note">${escapeHtml(fact.label_ko)} ${asArray(fact.sources).map(source => sourceLink(source.url, `${source.publisher}${source.published_at ? ` ${source.published_at}` : ''} ↗`)).join(' ')}</p>`).join('');
    const first = events[0];
    const [statusLabel, statusTier] = THREAT_STATUS[threat.status] || ['상태 미상', 'neutral'];
    const statusHtml = threat.status === 'recent_events_reported'
      ? `<div class="shipping-callout warning"><strong>홍해 우회로에 대한 후티 반군의 봉쇄 위협이 보도되고 있습니다.</strong> ${first ? `${escapeHtml(first.date)} ${escapeHtml(first.event_ko)} 이후` : ''} 얀부 앞바다와 바브엘만데브에서 공격이 이어졌습니다(최근 기록 ${escapeHtml(threat.latest_event_date || '—')}, 기록 검토 ${escapeHtml(threat.reviewed_at || '—')}). 아래는 출처가 달린 수기 기록이며 실시간 경보가 아닙니다. 최신 상황은 통항 여건 확인의 공식 경보 원문을 보세요.</div>`
      : threat.status === 'log_review_stale'
        ? `<div class="shipping-callout info"><strong>위협 기록 검토 필요.</strong> 마지막 검토(${escapeHtml(threat.reviewed_at || '—')}) 후 ${formatNumber(threat.days_since_review)}일이 지나 현재 위협 여부를 표시하지 않습니다.</div>`
        : `<div class="shipping-callout info">최근 ${formatNumber(threat.recent_event_window_days)}일 안에 기록된 사건이 없습니다(검토 ${escapeHtml(threat.reviewed_at || '—')}).</div>`;
    const timeline = events.length ? table(['날짜', '사건', '위치', '근거', '출처'], [...events].reverse().map(event => `<tr>
      <td>${escapeHtml(event.date)}${event.date_precision === 'month' ? '<br><small>월 단위</small>' : ''}</td>
      <td>${escapeHtml(event.event_ko)}</td>
      <td>${escapeHtml(event.location_ko || '')}</td>
      <td>${badge(event.evidence_label_ko || event.evidence_class, event.evidence_class === 'official_statement' ? 'observed' : 'neutral')}</td>
      <td>${asArray(event.sources).map(source => sourceLink(source.url, `${source.publisher} ↗`)).join('<br>')}</td>
    </tr>`).join('')) : '';

    const yanbu = bypass.yanbu_port_activity || {};
    const portSource = bypass.sources?.portwatch_ports || {};
    const yanbuBody = asArray(yanbu.monthly).length ? `
      <div class="shipping-chart-wrap"><canvas id="shipping-bypass-yanbu-chart"></canvas></div>
      ${definitionRows([
        ['최근 7일 평균', finite(yanbu.recent_7d_mean_tonnes_per_day) ? `${formatTonnes(yanbu.recent_7d_mean_tonnes_per_day)}/일` : '—'],
        ['직전 28일 평균', finite(yanbu.prior_28d_mean_tonnes_per_day) ? `${formatTonnes(yanbu.prior_28d_mean_tonnes_per_day)}/일` : '—'],
        ['변화', finite(yanbu.change_pct) ? formatPct(yanbu.change_pct, 1) : '—'],
        ['기준일', escapeHtml(yanbu.latest_date || '—')],
        ['수집 상태', sourceStatusBadge(portSource.status)]
      ])}
      <p class="shipping-note">${escapeHtml(yanbu.warning_ko || '')}</p>
      <p class="shipping-note">${escapeHtml(asArray(yanbu.ports).map(port => port.portname).join(' + '))} 합계 · 실선 올해, 점선 전년${asArray(yanbu.monthly).some(row => row.partial_month) ? ` · 관측일이 모자란 달: ${escapeHtml(asArray(yanbu.monthly).filter(row => row.partial_month).map(row => `${row.month}(${row.days_observed}일)`).join(', '))}` : ''} ${sourceLink(portSource.source_url, 'PortWatch ↗')}</p>`
      : '<div class="shipping-callout warning">얀부항 PortWatch 자료를 아직 받지 못했습니다.</div>';

    const comparison = bypass.official_crude_comparison || {};
    const hasComparison = asArray(comparison.series).some(series => asArray(series.points).length);
    const comparisonBody = hasComparison ? `
      <div class="shipping-chart-wrap"><canvas id="shipping-bypass-eia-chart"></canvas></div>
      <p class="shipping-note">EIA 분기 일평균 · 원유+콘덴세이트 · 실선 올해, 점선 전년. ${escapeHtml(comparison.warning_ko || '')}</p>`
      : '<div class="shipping-callout warning">EIA 해협별 원유 자료를 아직 받지 못했습니다.</div>';

    return `
      ${panel('HORMUZ BYPASS · RED SEA', escapeHtml(route.label_ko || '호르무즈 우회로'), `
        ${chain}
        <p class="shipping-note" style="margin-top:0">${escapeHtml(route.note_ko || '')}</p>
        ${facts}
        <div style="margin-top:14px">${statusHtml}</div>
        ${timeline}`, badge(statusLabel, statusTier))}
      <div class="shipping-grid two-columns">
        ${panel('YANBU · PORTWATCH', '얀부항 탱커 선적 (AIS 추정, 월평균)', yanbuBody, badge('AIS 추정', 'estimated'))}
        ${panel('EIA · CRUDE + CONDENSATE', '해협별 원유 분기 일평균', comparisonBody, badge('기관 분기 평균', 'estimated'))}
      </div>`;
  };

  const drawBypassCharts = (mount, bypass) => {
    const monthly = asArray(bypass?.yanbu_port_activity?.monthly);
    const yanbu = overlayChart(mount, 'shipping-bypass-yanbu-chart', [{
      label: '얀부 탱커 수출 추정', color: '#818cf8',
      points: monthly.map(row => ({ period_start: `${row.month}-01`, value: row.tanker_export_tonnes_per_day }))
    }], 'monthly', { formatValue: value => `${formatTonnes(value)}/일`, formatTick: formatTonnes });
    const series = asArray(bypass?.official_crude_comparison?.series).filter(row => asArray(row.points).length);
    const crude = overlayChart(mount, 'shipping-bypass-eia-chart', series.map(row => ({
      label: row.label_ko, color: BYPASS_COLORS[row.chokepoint_id] || SHIP_TYPE_COLORS.other, points: row.points
    })), 'quarterly', { scale: 1e4, formatValue: formatManBarrels, formatTick: value => `${formatNumber(value, 0)}만` });
    return [yanbu, crude].filter(Boolean);
  };

  let officialCharts = [];
  const renderOfficialCargoInto = (mount, point) => {
    if (!mount) return;
    officialCharts.forEach(chart => { try { chart.destroy(); } catch (_) { /* already gone */ } });
    activeCharts = activeCharts.filter(chart => !officialCharts.includes(chart));
    officialCharts = [];
    if (!point.officialCargo && !point.reconstruction && !point.bypass && !point.annualOutlook) { mount.innerHTML = ''; return; }
    mount.innerHTML = `<div class="shipping-content" style="margin-top:18px">
      ${renderOfficialCargo(point.officialCargo, point)}
      ${renderHormuzAnnualOutlook(point.annualOutlook)}
      ${renderBypass(point.bypass, point)}
      ${renderReconstruction(point.reconstruction)}
    </div>`;
    const { oil, lng } = eiaQuarterly(asArray(point.officialCargo?.reported_series));
    officialCharts.push(...[
      overlayChart(mount, 'shipping-official-series-chart', OIL_SERIES.map(([key, label, color]) => ({
        label, color, width: key === 'total_oil' ? 3 : 2,
        points: oil.filter(row => row.cargo_category === key)
      })), 'quarterly', { scale: 1e4, formatValue: formatManBarrels, formatTick: value => `${formatNumber(value, 0)}만` }),
      overlayChart(mount, 'shipping-official-lng-chart', [{ label: 'LNG', color: LNG_COLOR, points: lng }], 'quarterly',
        { formatValue: formatBcf, formatTick: value => formatNumber(value, 1) }),
      ...drawBypassCharts(mount, point.bypass)
    ].filter(Boolean));
    bindPopovers(mount);
  };

  const CORE_CHOKEPOINT_IDS = ['suez', 'bab_el_mandeb', 'hormuz', 'panama', 'malacca'];

  // Year-over-year, not a floored shortfall: each chokepoint against its own
  // same 7 weekdays 52 weeks earlier, so a rise reads as a rise and straits of
  // very different size share one axis. The engine computes every value
  // (`chokepoint_trend`); this only draws.
  const TREND_COLORS = ['#38bdf8', '#f87171', '#fbbf24', '#34d399', '#a78bfa', '#f472b6', '#fb923c', '#94a3b8', '#2dd4bf'];
  const signedPct = (value, digits = 0) => finite(value) ? `${Number(value) > 0 ? '+' : ''}${formatPct(value, digits)}` : '—';

  const trafficSummaryOf = point => point.live?.traffic_summary?.contract_version === 'chokepoint-traffic-v1'
    && point.live.traffic_summary.unit === 'estimated_trade_tonnes_per_day' ? point.live.traffic_summary : null;

  // Read engine percentages only. Different comparison windows, native cargo
  // units and source coverage are never recomputed or blended in the browser.
  const renderTrafficComparisons = summary => `<div class="shipping-note" style="display:flex;flex-wrap:wrap;gap:4px 10px;margin:6px 0" aria-label="AIS 포착량 기간별 변화율">
    ${[['week', '전주'], ['month', '전월'], ['year', '전년']].map(([key, label]) => {
      const comparison = summary?.comparisons?.[key];
      const baseline = comparison?.baseline;
      const title = comparison ? `${comparison.label_ko} · 기준 ${baseline?.start_date || '—'}~${baseline?.end_date || '—'}${comparison.status === 'zero_baseline' ? ' · 기준량 0으로 변화율 미산출' : comparison.status !== 'available' ? ' · 일별 자료 부족' : ''}` : '일별 비교 자료 없음';
      return `<span title="${escapeHtml(title)}">${label} <b>${comparison?.status === 'available' ? signedPct(comparison.change_pct, 1) : '—'}</b></span>`;
    }).join('')}
  </div>`;

  const renderTrafficComposition = summary => {
    const rows = asArray(summary?.ship_types).filter(row => finite(row.current?.value)).slice(0, 3);
    if (!rows.length) return '<p class="shipping-note">선종별 일별 자료 부족</p>';
    const { start_date: from, end_date: to } = rows[0].current;
    return `<div aria-label="AIS 추정 화물중량 선종 구성" style="margin:8px 0">
      ${from && to ? `<small class="shipping-note">선종 비중 (${escapeHtml(dotRange(from, to))})</small>` : ''}
      ${rows.map(row => `<div style="margin:5px 0">
        <div style="display:flex;justify-content:space-between;gap:5px;font-size:10px;color:#94a3b8">
          <span>${escapeHtml(row.label_ko)}</span>
          <span>${formatTonnes(row.current.value)}/일${finite(row.share_pct) ? ` · ${formatPct(row.share_pct, 1)}` : ''}</span>
        </div>
        ${finite(row.share_pct) ? `<div style="height:3px;background:#1e293b;margin-top:3px;border-radius:2px"><div style="height:3px;width:${Number(row.share_pct)}%;background:${SHIP_TYPE_COLORS[row.metric_key] || '#94a3b8'};border-radius:2px"></div></div>` : ''}
      </div>`).join('')}
      ${finite(summary.remaining_types_share_pct) ? `<small class="shipping-note">기타·미분류 ${formatPct(summary.remaining_types_share_pct, 1)}</small>` : '<small class="shipping-note">선종 비중 미산출 · 구성 자료 불충분</small>'}
    </div>`;
  };
  // ------------------------------------------------ global chokepoint cargo
  // global_trade_mix.yml: which economies' container cargo and goods pass each
  // chokepoint (30 economies, Comtrade x searoute). Loaded when the tab opens.
  const GLOBAL_MIX_URL = '/public/data/global_trade_mix_v1.json';
  const GLOBAL_LANES_URL = '/public/data/global_lanes_v1.json';
  const lazyJson = url => {
    let promise = null;
    return () => {
      promise = promise || fetch(url, { cache: 'no-cache' })
        .then(response => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); })
        .catch(error => { promise = null; throw error; });
      return promise;
    };
  };
  const loadGlobalMix = lazyJson(GLOBAL_MIX_URL);
  const loadGlobalLanes = lazyJson(GLOBAL_LANES_URL);
  // shipping_insurance.yml: JWC Listed Areas (public war-risk area circular)
  // joined to the corridors above. Areas only -- premium rates are not public.
  const loadInsurance = lazyJson('/public/data/shipping_insurance_v1.json');
  const jwcAreasFor = (ins, id) => {
    const ids = asArray(asArray(ins?.corridors).find(c => c.id === id)?.jwc_listed_areas);
    return asArray(ins?.jwc?.areas).filter(a => ids.includes(a.id));
  };
  const jwcSource = ins => {
    const j = ins?.jwc || {};
    const when = j.circular_date ? formatDate(j.circular_date) : j.circular_month ? `${j.circular_month} 게시` : '';
    return `${escapeHtml(j.circular || 'JWC')}${when ? ` (${escapeHtml(when)})` : ''}${j.latest_pdf_url ? ` · <a href="${escapeHtml(j.latest_pdf_url)}" target="_blank" rel="noopener">원문 PDF ↗</a>` : ''}${j.status === 'stale' ? ' · <span style="color:#fbbf24">최근 수집 실패, 이전 회람 기준</span>' : ''}`;
  };
  // War-risk cover in steps. JWC listing moves an area from 1 to 2; 3 is where
  // underwriters decline some ships or a state-backed facility steps in; 4 is
  // the automatic termination every war policy carries.
  const COVER_TIERS = [
    { tier: 1, name: '기본 보험 포함', short: '기본 포함 · 추가 비용 없음', color: '#64748b', text: '지정되지 않은 해역. 연간 선체 전쟁보험에 추가 비용 없이 들어 있습니다.' },
    { tier: 2, name: '지정 해역 · 추가 보험료', short: '지정 · 사전 통지 + 추가 보험료', color: '#f87171', text: '들어가기 전에 보험사에 알리고, 항차마다 추가 보험료를 따로 협의합니다. 보험사는 보통 7일 전 통지로 조건을 다시 매길 수 있어 위험이 커지면 요율이 바로 오릅니다.' },
    { tier: 3, name: '고위험 · 인수 제한 가능', short: '고위험 · 인수 제한 가능', color: '#e11d48', text: '실제 봉쇄·통항 급감 같은 공식 신호가 있는 지정 해역. 보험사가 선박의 국적·소유주·기항지에 따라 인수를 거절하거나 조건을 크게 강화할 수 있고, 정부가 뒷받침하는 보험이 대신하기도 합니다.' },
    { tier: 4, name: '자동 종료', short: '보험 자동 종료 (현재 없음)', color: '#7f1d1d', text: '강대국 사이 전쟁이나 핵무기 사용 시 전쟁위험 보험 자체가 자동으로 끝납니다. 지금 해당하는 해역은 없습니다.' }
  ];
  // Korean names for JWC-listed countries outside the 30 economies.
  const RISK_COUNTRY_KO = { IRN: '이란', IRQ: '이라크', KWT: '쿠웨이트', QAT: '카타르', BHR: '바레인', OMN: '오만', YEM: '예멘', ERI: '에리트레아', DJI: '지부티', SDN: '수단', SOM: '소말리아', UKR: '우크라이나', RUS: '러시아', BLR: '벨라루스', ISR: '이스라엘', LBN: '레바논', SYR: '시리아', NGA: '나이지리아', BEN: '베냉', TGO: '토고', VEN: '베네수엘라', GUY: '가이아나', LBY: '리비아', MOZ: '모잠비크', ARE: 'UAE', SAU: '사우디아라비아' };
  const coverTier = n => COVER_TIERS.find(t => t.tier === n) || COVER_TIERS[1];
  // The card leads with what holds now: the circular still lists it (and for how
  // long), and what PortWatch saw pass lately. Background is one line.
  const EVENT_KO = { military_physical_closure: '군사적 봉쇄', physical_chokepoint_closure: '물리적 폐쇄', commercial_war_risk: '전쟁위험 회피 우회', operational_restriction: '운영 제한' };
  const REASON_KO = { event_active: '공식 사건 진행 중', event_recent: '1년 안의 공식 사건', ais_drop: 'AIS 통항 급감 지속', structural_low: '1년 통항이 최단 항로 모델의 1/3 미만' };
  const monthsAgo = days => days >= 60 ? `${Math.round(days / 30.4)}개월` : `${days}일`;
  const riskEventLine = area => asArray(area?.signals?.events).map(e => `<strong>최근 사건:</strong> ${escapeHtml(formatDate(e.start_date))}~${e.end_date ? escapeHtml(formatDate(e.end_date)) : ''} ${escapeHtml(EVENT_KO[e.event_type] || e.event_type || '')}${e.status === 'active' ? ' — <strong>진행 중</strong>' : ` — 해제 후 ${monthsAgo(e.days_since_end)}`} <small style="color:#94a3b8">(${escapeHtml(asArray(e.sources).map(x => String(x.name || '').split(/[ —-]/)[0]).filter(Boolean).join('·'))})</small>`).join('<br>');
  const riskAreaCard = (ins, area, iso3 = null, countryLabel = '', transitHtml = '') => {
    if (!area) return '';
    const t = coverTier(area.cover_tier);
    const j = ins?.jwc || {};
    const c = iso3 ? asArray(j.listed_countries).find(x => x.iso3 === iso3) : null;
    const years = area.listed_since ? new Date().getFullYear() - area.listed_since : null;
    const now = `<strong>지금:</strong> JWC ${escapeHtml(j.circular || '')}${j.circular_date ? ` (${escapeHtml(formatDate(j.circular_date))})` : ''} 기준 지정 유지${years !== null ? ` · ${area.listed_since}년부터 ${years > 0 ? `${years}년째` : '올해 지정'}` : ''}`;
    return `<div class="shipping-callout gflow-riskcard" style="border-left:3px solid ${t.color}">
      <button type="button" class="shipping-link-button" data-gflow-riskclose style="float:right">닫기 ✕</button>
      <strong>${escapeHtml(countryLabel ? `${countryLabel} · ${area.name_ko}` : area.name_ko)}</strong>
      ${asArray(area.risk_types).map(r => `<span class="shipping-chip" style="margin-left:6px">${escapeHtml(r)}</span>`).join('')}
      <span class="shipping-chip" style="margin-left:6px;white-space:normal;border-color:${t.color};color:${t.color}">보험 ${t.tier}단계 · ${escapeHtml(t.name)}${area.cover_tier_basis === 'override' ? ' (편집 판단)' : area.cover_tier_basis === 'auto' ? ' (자동 판정)' : ''}</span>
      <ul style="margin:8px 0 4px 18px;padding:0">
        <li style="margin:2px 0">${now}</li>
        ${riskEventLine(area) ? `<li style="margin:2px 0">${riskEventLine(area)}</li>` : ''}
        ${transitHtml ? `<li style="margin:2px 0">${transitHtml}</li>` : ''}
        ${area.cover_tier_basis === 'override' && area.cover_tier_override_reason_ko ? `<li style="margin:2px 0"><strong>${t.tier}단계 근거:</strong> ${escapeHtml(area.cover_tier_override_reason_ko)}</li>` : asArray(area?.signals?.reasons).length && t.tier >= 3 ? `<li style="margin:2px 0"><strong>${t.tier}단계 근거 (자동):</strong> ${escapeHtml(area.signals.reasons.map(r => REASON_KO[r] || r).join(' · '))}</li>` : ''}
        ${area.cover_note_ko ? `<li style="margin:2px 0"><strong>보험:</strong> ${escapeHtml(area.cover_note_ko)}</li>` : ''}
        ${area.background_ko ? `<li style="margin:2px 0;color:#94a3b8"><strong>배경:</strong> ${escapeHtml(area.background_ko)}</li>` : ''}
      </ul>
      ${c?.partial ? `<p class="shipping-note" style="margin:4px 0"><strong>지정 범위:</strong> 나라 전체가 아니라 일부 지역만 — <small>${escapeHtml(String(c.scope_en || '').slice(0, 160))}</small></p>` : ''}
      <small style="color:#64748b">지정·경계: 회람 자동 · 사건: IMO·JMIC 기록 · 통항: PortWatch·EIA · 단계: ${area.cover_tier_basis === 'override' ? '편집 판단' : '자동 규칙'} · 배경: 편집 (${escapeHtml(area.notes_as_of || '')})</small>
    </div>`;
  };

  // One callout for the JWC listed areas a lane/route/chokepoint passes through.
  // extra: [{ area, via }] for areas a lane enters without crossing one of the named straits.
  const jwcNote = (ins, ids, corridorName, extra = []) => {
    const hits = new Map();
    asArray(ids).forEach(id => jwcAreasFor(ins, id).forEach(a => hits.set(a.id, { area: a, ids: [...(hits.get(a.id)?.ids || []), id] })));
    extra.forEach(({ area, via }) => { if (!hits.has(area.id)) hits.set(area.id, { area, ids: [], via }); });
    if (!hits.size) return '';
    return `<div class="shipping-callout gflow-jwc"><strong>전쟁위험 지정 해역 통과 (JWC):</strong> ${[...hits.values()].map(({ area, ids: via, via: how }) => `${escapeHtml(area.name_ko)} <small style="color:#94a3b8">— ${escapeHtml(how || via.map(corridorName).join('·'))}</small>`).join(' · ')}<br>
      <small style="color:#94a3b8">로이즈 시장 합동전쟁위원회가 지정한 해역입니다. 들어가는 배는 보통 보험사에 미리 알리고 추가 전쟁위험 보험료를 따로 협의합니다. 요율은 공개되지 않습니다. ${jwcSource(ins)}</small></div>`;
  };
  // Listed areas behind one chokepoint card. Two links, both from the file: the
  // corridor join, and the area's own AIS signal (how the Bosporus is tied to
  // the Black Sea, which has no corridor). `direct` is claimed only when the
  // boundary the circular itself prints holds the strait; an approximate
  // outline, or a point outside it (Suez: the circular leaves out Egyptian
  // waters), means the sea it leads to is listed, not the passage.
  const inRing = ([x, y], ring) => asArray(ring).reduce((inside, [ax, ay], i) => {
    const [bx, by] = ring[(i || ring.length) - 1];
    return (ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax ? !inside : inside;
  }, false);
  const chokepointCover = (ins, point) => {
    const signalled = asArray(ins?.jwc?.areas).filter(area => asArray(area.signals?.ais).some(row => row.chokepoint_id === point.id));
    return [...new Set([...jwcAreasFor(ins, point.id), ...signalled])]
      .filter(area => area.listed === true)
      .map(area => ({
        area, tier: coverTier(area.cover_tier),
        direct: area.polygon_basis === 'circular' && asArray(point.coordinates).length === 2 && inRing(point.coordinates, area.sea_polygon)
      }))
      .filter(hit => hit.tier.tier >= 2)
      .sort((a, b) => b.tier.tier - a.tier.tier || Number(b.direct) - Number(a.direct));
  };
  const seaName = area => String(area.name_ko || '').replace(/\s*\(.*\)$/, '');
  const COVER_BADGE = { 2: '추가 보험료', 3: '인수 제한 가능', 4: '자동 종료' };
  const coverBadge = hits => {
    if (!hits.length) return '';
    const { area, tier, direct } = hits[0];
    return `<span class="shipping-cover-badge" style="--cover:${tier.color}">보험 ${tier.tier}단계 · ${COVER_BADGE[tier.tier]}${direct ? '' : `<small>이어지는 ${escapeHtml(seaName(area))} 기준</small>`}</span>`;
  };
  const coverDetail = (ins, point, hits) => !hits.length ? '' : `
    <section class="shipping-cover-detail" aria-label="전쟁위험 보험">
      <p class="shipping-panel-kicker">전쟁위험 보험</p>
      ${hits.map(({ area, tier, direct }) => `
        <p class="shipping-note"><strong>${direct
          ? '이 해협 자체가 지정 해역 안에 있습니다.'
          : `이 통로 자체가 아니라, 이어지는 바다(${escapeHtml(seaName(area))})가 지정 해역입니다.`}</strong> ${direct
          ? '회람에 적힌 경계 기준입니다.'
          : '통로 자체가 지정됐다는 내용은 자료에서 확인되지 않습니다. 아래 단계는 그 바다로 들어가는 배에 해당합니다.'}</p>
        ${riskAreaCard(ins, area)}
        <p class="shipping-note"><strong>${tier.tier}단계의 뜻:</strong> ${escapeHtml(tier.text)}</p>`).join('')}
      <p class="shipping-note">근거 회람: 로이즈 시장 합동전쟁위원회(JWC) ${jwcSource(ins)}${ins.jwc?.page_url ? ` · <a href="${escapeHtml(ins.jwc.page_url)}" target="_blank" rel="noopener">지정 해역 안내 ↗</a>` : ''}<br>보험료율은 공개되지 않아 싣지 않습니다.</p>
    </section>`;
  // Whole world, Atlantic on the left: the Americas' east coast near -80, the
  // US west coast wraps to 242.
  const GMAP = { W: 960, H: 450, lon0: -100, lon1: 260, lat0: -52, lat1: 70 };
  const gX = lon => (lon - GMAP.lon0) / (GMAP.lon1 - GMAP.lon0) * GMAP.W;
  const gY = lat => (GMAP.lat1 - lat) / (GMAP.lat1 - GMAP.lat0) * GMAP.H;
  const gWrap = lon => { let l = lon; while (l < GMAP.lon0) l += 360; while (l >= GMAP.lon1) l -= 360; return l; };
  const gLand = geo => asArray(geo?.features).filter(f => f.id !== 'ATA').map(feature => {
    // Unwrap each ring so it is continuous, then draw it at whichever 360-degree
    // offsets overlap the view (the US shows on both edges: East Coast left,
    // West Coast and Alaska right); the SVG clips the rest.
    const ring = r => {
      const pts = [];
      r.forEach(([lo, la], i) => {
        let l = lo;
        if (i) { const prev = pts[i - 1][0]; while (l - prev > 180) l -= 360; while (l - prev < -180) l += 360; }
        pts.push([l, la]);
      });
      const lo = Math.min(...pts.map(p => p[0])), hi = Math.max(...pts.map(p => p[0]));
      return [-360, 0, 360].filter(off => hi + off >= GMAP.lon0 && lo + off <= GMAP.lon1)
        .map(off => 'M' + pts.map(([l, la]) => `${gX(l + off).toFixed(1)},${gY(la).toFixed(1)}`).join('L') + 'Z').join('');
    };
    const g = feature.geometry || {};
    return g.type === 'Polygon' ? g.coordinates.map(ring).join('')
      : g.type === 'MultiPolygon' ? g.coordinates.map(p => p.map(ring).join('')).join('') : '';
  }).join('');
  const gPath = path => {
    // Lanes are continuous in longitude; shift the whole lane so it starts on the map.
    const shift = gWrap(path[0][0]) - path[0][0];
    return 'M' + path.map(([lo, la]) => `${gX(lo + shift).toFixed(1)},${gY(la).toFixed(1)}`).join('L');
  };
  // 지도 틀(서경 100°~동경 260°) 밖으로 나가는 항로(미국 걸프·대서양 쪽)를 좌우 한 벌씩 더 그려 잇는다.
  const gPathWrapped = (path, attrs, title = '') => [0, -GMAP.W, GMAP.W].map(dx =>
    `<path d="${gPath(path)}"${dx ? ` transform="translate(${dx},0)"` : ''} ${attrs}>${title}</path>`).join('');
  const chapterRow = (c, names) => Array.isArray(c)
    ? { hs2: c[0], name_ko: names[c[0]] || `HS ${c[0]}`, usd: c[1], share: c[2] }
    : { hs2: c.hs2, name_ko: c.name_ko, usd: c.usd, share: c.share_of_container_core };

  const renderGlobalCargoInto = (pane, point) => {
    pane.innerHTML = '<p class="shipping-empty">경제권 간 교역 자료를 불러오는 중…</p>';
    Promise.all([loadGlobalMix(), loadGlobalLanes(), loadWorldGeo().catch(() => null), loadInsurance().catch(() => null)]).then(([mix, lanes, geo, ins]) => {
      if (!pane.isConnected) return;
      const corridor = asArray(mix.corridors).find(c => c.id === point.id);
      if (!corridor) {
        pane.innerHTML = `<p class="shipping-empty">${escapeHtml(point.name_ko)}은(는) 글로벌 컨테이너 분석(${econ}, 주요 해협 8곳) 범위 밖입니다.</p>`;
        return;
      }
      const names = mix.chapter_names_ko || {};
      const econ = `${asArray(mix.countries).length}개 경제권`;
      const country = iso3 => asArray(mix.countries).find(c => c.iso3 === iso3)?.name_ko || iso3;
      const nodeName = node => {
        const port = asArray(lanes.ports).find(p => p.node === node);
        return port && port.node !== port.iso3 ? `${country(port.iso3)}·${port.port_ko}` : country(port?.iso3 || node);
      };
      const byNodes = new Map(asArray(lanes.lanes).map(l => [`${l.a}|${l.b}`, l]));
      const laneOf = (a, b) => byNodes.get(`${a}|${b}`) || byNodes.get(`${b}|${a}`);
      // Undirected node-pair flows through this chokepoint, from the engine's legs.
      const flows = new Map();
      asArray(mix.pairs).forEach(p => {
        const annual = p.container_core_usd_annualized ?? p.container_core_usd;
        asArray(p.legs).forEach(leg => {
          const lane = laneOf(leg.a, leg.b);
          if (!lane || !asArray(lane.corridors).includes(point.id)) return;
          const key = [leg.a, leg.b].sort().join('|');
          const row = flows.get(key) || { lane, usd: 0, top: {} };
          row.usd += annual * leg.share;
          const first = asArray(p.top_container_chapters)[0];
          if (first) { const c = chapterRow(first, names); row.top[c.hs2] = (row.top[c.hs2] || 0) + annual * leg.share; }
          flows.set(key, row);
        });
      });
      const ranked = [...flows.values()].sort((a, b) => b.usd - a.usd).slice(0, 25);
      const max = Math.max(1, ...ranked.map(f => f.usd));
      const lines = ranked.map(f => {
        const top = Object.entries(f.top).sort((a, b) => b[1] - a[1])[0]?.[0];
        return `<path d="${gPath(f.lane.path)}" fill="none" stroke="${mixColor(top)}" stroke-width="${(1 + 7 * Math.sqrt(f.usd / max)).toFixed(1)}" stroke-linecap="round" opacity="0.7">
          <title>${escapeHtml(`${nodeName(f.lane.a)} ↔ ${nodeName(f.lane.b)} · ${formatUsdShort(f.usd)}/년 · 해로 ${formatNumber(f.lane.distance_nm)}nm`)}</title></path>`;
      }).join('');
      const [cx, cy] = [gX(gWrap(point.coordinates?.[0] ?? 0)), gY(point.coordinates?.[1] ?? 0)];
      const closure = asArray(mix.closures).find(c => c.id === point.id);
      const splitNote = Object.entries(mix.node_splits || {}).filter(([, v]) => v.basis === 'config_default').map(([iso3]) => country(iso3));
      // Shortest-route model vs PortWatch's observed container transits (last 365 days),
      // read against the ratio on undisturbed corridors.
      const observed = asArray(mix.observed_check?.corridors).find(r => r.id === point.id);
      const observedNote = !observed ? '' : (() => {
        const v = observed.vs_baseline;
        const head = '<strong>실제 통항과 대조:</strong> ';
        const tail = ` <small style="color:#64748b">PortWatch 최근 1년 컨테이너 통항(추정 톤) ÷ 모델, 최단 항로대로 다니는 ${escapeHtml(asArray(mix.observed_check.baseline_corridors).map(id => asArray(mix.corridors).find(c => c.id === id)?.name_ko || id).join('·'))}의 평소 비율(${formatNumber(mix.observed_check.baseline_ratio, 2)})로 나눈 값.</small>`;
        if (v < 0.67 && closure && !(closure.avg_extra_nm > 0)) return `<div class="shipping-callout">${head}지금 이 해협을 실제로 지나는 컨테이너 화물은 최단 항로 기준 모델의 <strong>약 ${formatPct(v * 100, 0)}</strong> 수준입니다. 바다로 돌아갈 길이 없는 해협이라, 줄어든 만큼 이 해협 안쪽 항만의 물동량 자체가 줄었다는 뜻입니다.${tail}</div>`;
        if (v < 0.67) return `<div class="shipping-callout">${head}지금 이 해협을 실제로 지나는 컨테이너 화물은 최단 항로 기준 모델의 <strong>약 ${formatPct(v * 100, 0)}</strong> 수준입니다. 나머지는 다른 길로 돌아가고 있는 것으로 보입니다. 아래 금액·품목은 '최단 항로라면 지날 화물'로 읽으세요.${tail}</div>`;
        if (v > 1.5) return `<div class="shipping-callout">${head}실제 통항이 최단 항로 기준 모델의 <strong>약 ${formatNumber(v, 1)}배</strong>입니다. 다른 해협을 피해 돌아온 화물이 몰려 있습니다. 아래 금액은 평소 이 길을 쓰는 화물만입니다.${tail}</div>`;
        return `<p class="shipping-note">${head}실제 통항이 모델과 평소 수준으로 맞습니다(평소 대비 ${formatNumber(v, 2)}).${tail}</p>`;
      })();
      pane.innerHTML = `
        <div class="shipping-kpi-grid">
          ${kpi('지나는 컨테이너 화물 (연)', formatUsdShort(corridor.container_core_usd), `${econ} 해상 교역의 ${formatPct((corridor.share_of_intra_asia || 0) * 100, 0)}`)}
          ${kpi('적재 컨테이너 (연, 추정)', finite(corridor.container_core_teu_est) ? formatTeuShort(corridor.container_core_teu_est) : '—', `국가 쌍 구간 ${formatNumber(corridor.pairs)}개`)}
        </div>
        ${observedNote}
        ${jwcNote(ins, [point.id], id => asArray(mix.corridors).find(c => c.id === id)?.name_ko || id)}
        <div style="margin:10px 0">${asArray(corridor.top_chapters).map(c => `<span class="shipping-chip"><i class="mix-dot" style="background:${mixColor(c.hs2)}"></i>${escapeHtml(c.name_ko)} ${formatPct(c.share * 100, 0)}</span>`).join(' ')}</div>
        <div class="cascade-map-wrap"><svg viewBox="0 0 ${GMAP.W} ${GMAP.H}" class="cascade-map-svg" role="img" aria-label="${escapeHtml(point.name_ko)}을 지나는 컨테이너 화물 흐름">
          <rect width="${GMAP.W}" height="${GMAP.H}" fill="#0b1220" />
          <path d="${gLand(geo)}" fill="#1e293b" stroke="#334155" stroke-width="0.4" />
          ${lines}
          <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="9" fill="none" stroke="#f87171" stroke-width="2" />
          <text x="${(cx + 12).toFixed(1)}" y="${(cy - 8).toFixed(1)}" class="cascade-lane-label is-closed">${escapeHtml(point.name_ko)}</text>
        </svg></div>
        <div class="mix-legend"><span>선 색 = 1위 품목, 굵기 = 연간 화물액 (상위 ${ranked.length}개 구간)</span></div>
        ${table(['주요 국가 쌍', { label: '연간 화물액', align: 'right' }],
          asArray(corridor.top_pairs).map(p => `<tr><td>${escapeHtml(country(p.origin))} → ${escapeHtml(country(p.destination))}</td><td style="text-align:right;font-weight:600">${formatUsdShort(p.container_core_usd)}</td></tr>`).join(''))}
        ${closure ? `<div class="shipping-callout" style="margin-top:14px"><strong>${escapeHtml(point.name_ko)}이 막히면:</strong>
          ${closure.affected_usd ? `연 ${formatUsdShort(closure.affected_usd)}${finite(closure.affected_teu) ? ` (약 ${formatTeuShort(closure.affected_teu)})` : ''}의 화물이 ${escapeHtml(closure.via_ko || '우회')} 경로로 평균 +${formatNumber(closure.avg_extra_nm)}해리(편도 약 +${formatNumber(closure.avg_extra_days, 1)}일)를 더 갑니다.${finite(closure.extra_capacity_teu) ? ` 같은 화물을 실으려면 선복 약 ${formatTeuShort(closure.extra_capacity_teu)}가 더 필요합니다.` : ''}` : ''}
          ${closure.stranded_usd ? ` 우회로가 없는 화물(항만이 해협 안쪽)은 연 ${formatUsdShort(closure.stranded_usd)}입니다.${point.id === 'malacca' ? (mix.node_splits?.MYS ? ` 말레이시아 교역 중 해협 안쪽 포트클랑 몫(${formatPct((mix.node_splits.MYS.shares?.MYS_W || 0) * 100, 0)})입니다. 해협 밖 탄중펠레파스 몫은 우회 화물로 셌습니다. 실제로는 클랑 화물 일부도 탄중펠레파스·육로로 돌릴 수 있어 상한으로 보세요.` : ' 말레이시아를 해협 안쪽 포트클랑 하나로 대표해 계산한 값이라, 해협 밖 탄중펠레파스·동해안 항만으로 돌릴 수 있는 화물만큼 과대평가돼 있습니다.') : ''}` : ''}
          ${closure.far_end_only?.rerouted_usd ? `<br><br><strong>${escapeHtml(closure.far_end_only.scenario_ko || '한쪽 입구만 막힐 때')}:</strong> 해협 안쪽 항만 화물 중 연 ${formatUsdShort(closure.far_end_only.rerouted_usd)}는 ${escapeHtml(closure.far_end_only.via_ko || '열린 쪽으로 우회')}해 평균 +${formatNumber(closure.far_end_only.avg_extra_nm)}해리를 더 갑니다(유럽·인도·중동 화물은 원래 북쪽으로 나가 거의 영향 없음).${closure.far_end_only.still_stranded_usd > 0 ? ` 그래도 묶이는 화물은 연 ${formatUsdShort(closure.far_end_only.still_stranded_usd)}입니다.` : ' 묶이는 화물은 없습니다.'}${finite(closure.far_end_only.extra_capacity_teu) ? ` 이 경우 추가로 필요한 선복은 모두 합쳐 약 ${formatTeuShort(closure.far_end_only.extra_capacity_teu)}입니다.` : ''}` : ''}</div>` : ''}
        <p class="shipping-note">${escapeHtml(mix.boundary_ko || '')}${splitNote.length ? ` 지금 ${escapeHtml(splitNote.join(', '))}의 항만 배분은 가정값입니다.` : ''} Comtrade ${formatDate(mix.generated_at)} 수집. 30개 경제권 밖(아프리카 대부분, 중남미 일부 등)의 화물은 포함하지 않습니다.</p>`;
    }).catch(() => {
      if (!pane.isConnected) return;
      pane.innerHTML = '<p class="shipping-empty">글로벌 컨테이너 화물 자료가 아직 없습니다 (매주 목요일 갱신).</p>';
    });
  };

  const renderChokepoints = (data, root, showAll = false) => {
    destroyCharts();
    const allPoints = data.ui.chokepoints;
    const points = showAll
      ? allPoints
      : allPoints.filter(point => CORE_CHOKEPOINT_IDS.includes(point.id));
    const trendById = new Map(asArray(data.chokepoint_trend?.points).map(row => [row.chokepoint_id, row]));
    const trendOf = point => trendById.get(point.id) || {};
    const cards = points.map(point => {
      const display = point.display || {};
      const trend = trendOf(point);
      const latest = latestOfficialCargo(point) || trend.official_latest;
      const summary = trafficSummaryOf(point);
      const officialPrimary = point.id === 'hormuz' && latest && finite(latest.value);
      const isStale = Boolean(display.is_stale);
      const windowText = summary?.current?.start_date && summary.current.end_date
        ? ` (${escapeHtml(dotRange(summary.current.start_date, summary.current.end_date))})` : '';
      return `<article class="shipping-chokepoint-card" data-chokepoint="${escapeHtml(point.id)}"
                       role="button" tabindex="0" aria-expanded="false">
        <div class="shipping-chokepoint-head">
          <div><span>${escapeHtml(point.name_en)}</span><h3>${escapeHtml(point.name_ko)}</h3></div>
          ${badge(officialPrimary ? '공식 발표' : 'AIS 추정', officialPrimary ? 'estimated' : 'neutral')}
        </div>
        <div data-choke-cover="${escapeHtml(point.id)}"></div>
        <strong class="shipping-change" style="font-size:clamp(18px,2vw,26px)">${officialPrimary
          ? formatOfficialValue(latest.value, latest.unit)
          : `${formatTonnes(summary?.current?.value)}/일`}</strong>
        <p>${officialPrimary ? `석유 전체 · ${escapeHtml(latest.publisher)} · ${escapeHtml(publicationPeriod(latest))}` : `전체 선종 · AIS 포착 최근 7일 평균${windowText}`}</p>
        ${officialPrimary ? `<p class="shipping-note">전체 AIS 포착 ${formatTonnes(summary?.current?.value)}/일 · 최근 7일 평균${windowText}</p>` : ''}
        ${renderTrafficComposition(summary)}
        <small class="shipping-note">전체 AIS 포착량 변화</small>
        ${renderTrafficComparisons(summary)}
        ${trend.official_vs_ais?.status === 'ais_undercount_likely' ? '<small class="shipping-note">기관 자료 대비 AIS 미포착 유의</small>' : ''}
        ${latest && !officialPrimary ? `<p class="shipping-note">석유 참고 ${formatOfficialValue(latest.value, latest.unit)}<br>${escapeHtml(latest.publisher)} · ${escapeHtml(publicationPeriod(latest))}${latest.geography_scope === 'suez_canal_and_sumed_pipeline' ? ' · SUMED 포함' : ''}</p>` : ''}
        <p class="shipping-note">${latest ? `발표 ${formatDate(latest.source_published_at)} · ` : ''}AIS 기준 ${formatDate(trend.latest_date || display.latest_date || point.live.latest_date)}${isStale ? ' · 갱신 지연' : ''}</p>
      </article>`;
    }).join('');

    const body = `
      <p class="shipping-note">규모·선종 비중·변화율은 AIS 포착 추정 화물중량 기준입니다. 공식 석유 물량은 별도 기간 평균이며, AIS 감소율은 실제 석유 감소율·봉쇄율이 아닙니다.<br>비교 기준: 최근 7일 평균 ↔ 전주 7일 / 전월 같은 시점 7일 / 전년 같은 요일 7일. 전월은 달 전체 평균이 아닙니다.<br><span data-choke-cover-note>보험 표시는 전쟁위험 지정 해역(JWC 회람)과 이어지는 것이 확인된 곳에만 붙습니다. 표시가 없다고 안전하다는 뜻은 아닙니다.</span></p>
      <div class="shipping-panel-tools" style="justify-content:space-between;flex-wrap:wrap;margin-bottom:12px">
        <span class="shipping-note">${showAll ? '전체' : '핵심'} ${formatNumber(points.length)}개 통로 · 클릭하면 상세</span>
        <button type="button" class="shipping-secondary-control" id="shipping-chokepoint-scope-toggle" aria-pressed="${showAll}">
          ${showAll ? '핵심 5개만 보기' : `전체 ${formatNumber(allPoints.length)}개 통로 보기`}
        </button>
      </div>
      <div class="shipping-chokepoint-grid">${cards}</div>
      <div id="shipping-chokepoint-detail"></div>
      <details id="shipping-ais-overview" style="margin-top:18px">
        <summary class="shipping-secondary-control">AIS 포착량 변화 비교 · 보조지표</summary>
        ${panel('AIS SIGNAL', 'AIS 포착 추정 물량 · 전년 대비', `
        <div class="shipping-chart-wrap tall"><canvas id="shipping-chokepoint-chart"></canvas></div>
        <p class="shipping-note">최근 7일과 52주 전 같은 7일의 AIS 포착 추정량 비교입니다. 호르무즈는 탱커, 나머지는 전체 선종입니다. 공식 석유 물량과 별개 지표입니다.</p>`,
        `<div class="shipping-panel-tools">
          ${popover('choke-def', '용어', '초크포인트 지표 읽는 법', `
            ${definitionRows([
              ['전년 대비', '최근 7일 평균 ÷ 52주 전 같은 요일 7일 평균 − 1 (AIS 포착 기준)'],
              ['최근 7일 vs 직전 28일', '단기 변화. 이미 붕괴한 기준선 안의 등락이라 전년 대비와 함께 봐야 함'],
              ['AIS 미포착 가능성 큼', '같은 분기 전년 대비로 AIS가 남긴 비율이 공식 추정이 남긴 비율의 절반 미만'],
              ['지표 한계', 'AIS 누락·조작과 집계 방식의 영향을 받으며 실제 봉쇄율이 아님']
            ])}
            <p class="shipping-note">톤과 배럴을 환산하거나 공식 발표와의 차이를 미포착 물량으로 계산하지 않습니다.</p>`)}
          ${badge('PortWatch AIS 추정', 'estimated')}
        </div>`)}
      </details>`;

    root.innerHTML = pageShell('shipping_chokepoints', body, data);

    root.querySelector('#shipping-chokepoint-scope-toggle')?.addEventListener('click', () => {
      renderChokepoints(data, root, !showAll);
    });

    const trended = points.filter(point => asArray(trendOf(point).dates).length);
    const labels = asArray(trendOf(trended[0] || {}).dates);
    const datasets = [];
    trended.forEach((point, index) => {
      const trend = trendOf(point);
      const color = TREND_COLORS[index % TREND_COLORS.length];
      const byDate = new Map(asArray(trend.dates).map((day, i) => [day, trend.yoy_pct[i]]));
      const name = `${point.name_ko}${trend.metric_key && trend.metric_key !== 'all' ? ` (AIS ${SHIP_TYPE_LABELS[trend.metric_key] || trend.metric_key})` : ''}`;
      datasets.push({ ...solidLine(name, labels.map(day => finite(byDate.get(day)) ? Number(byDate.get(day)) : null), color), borderWidth: 2 });
    });
    let overviewChart = null;
    root.querySelector('#shipping-ais-overview')?.addEventListener('toggle', event => {
      if (!event.target.open || overviewChart || !datasets.length) return;
      const options = lineChartOptions(value => signedPct(value, 1), { formatTick: value => `${value > 0 ? '+' : ''}${formatNumber(value, 0)}%` });
      options.scales.y.beginAtZero = false;
      options.scales.y.grid = { color: ctx => ctx.tick?.value === 0 ? 'rgba(248, 250, 252, 0.45)' : GRID_LINE, lineWidth: ctx => ctx.tick?.value === 0 ? 1.5 : 1 };
      options.scales.x.ticks.callback = function (value) { return String(this.getLabelForValue(value)).slice(5); };
      overviewChart = createChart(root, 'shipping-chokepoint-chart', { type: 'line', data: { labels, datasets }, options });
    });

    // Location stays visible. Only one information layer is mounted at a
    // time; the simulator/grid and research appendix load on demand.
    const detail = root.querySelector('#shipping-chokepoint-detail');
    const cardEls = [...root.querySelectorAll('[data-chokepoint]')];
    const chokeSegs = window.location.pathname.split('/').slice(2).filter(Boolean);
    let openId = null;

    // Insurance is a second file: cards stand without it, and a failed load
    // says so rather than leaving "no badge" to read as "no risk".
    const insuranceReady = cardEls.length
      ? loadInsurance().then(ins => asArray(ins?.jwc?.areas).some(area => area.listed === true) ? ins : null).catch(() => null)
      : Promise.resolve(null);
    if (cardEls.length) insuranceReady.then(ins => {
      const note = root.querySelector('[data-choke-cover-note]');
      if (!ins) {
        if (note) note.textContent = '보험 자료를 지금 불러오지 못해 보험 표시를 붙이지 못했습니다.';
        return;
      }
      points.forEach(point => {
        const slot = root.querySelector(`[data-choke-cover="${point.id}"]`);
        if (slot) slot.innerHTML = coverBadge(chokepointCover(ins, point));
      });
    });

    const clearDetailCharts = () => {
      const owned = new Set(activeCharts.filter(chart => chart.canvas && detail.contains(chart.canvas)));
      owned.forEach(chart => { try { chart.destroy(); } catch (_) { /* already gone */ } });
      activeCharts = activeCharts.filter(chart => !owned.has(chart));
      officialCharts = officialCharts.filter(chart => !owned.has(chart));
    };

    // initialTab only applies when restoring from a URL on cold load -- a
    // manual card click always falls through to each point's own default tab,
    // same as before this param existed.
    const openDetail = async (id, initialTab) => {
      openId = openId === id ? null : id;
      cardEls.forEach(card => {
        const on = card.dataset.chokepoint === openId;
        card.classList.toggle('is-active', on);
        card.setAttribute('aria-expanded', String(on));
      });
      clearDetailCharts();
      if (!openId) {
        detail.innerHTML = '';
        shipSyncUrl('shipping_chokepoints', []);
        return;
      }

      const point = points.find(p => p.id === openId);
      const risk = point.risk_context || {};
      const hasOfficial = publishedOfficialRows(point.officialCargo).some(row => finite(row.value));
      const hasScenarios = data.ui.baseScenarios.some(item => item.chokepoint_id === point.id);
      // The simulator is its own screen now; old /<id>/simulator links land there.
      if (initialTab === 'simulator' && hasScenarios) {
        openSimulatorFor(point.id);
        return;
      }
      // Official and AIS volumes share one tab; old /official and /ais links land on it.
      const tabs = [['volume', '물동량'], ['cargo', '컨테이너 화물'], ['conditions', '통항 여건']];
      const requestedTab = ['official', 'ais'].includes(initialTab) ? 'volume' : initialTab;
      let activeTab = (requestedTab && tabs.some(([key]) => key === requestedTab)) ? requestedTab : 'volume';
      shipSyncUrl('shipping_chokepoints', [openId, activeTab]);

      detail.innerHTML = `
        ${renderCommodityOverview(point)}
        <div data-choke-cover-detail></div>
        <div class="shipping-detail-grid">
          ${panel('LOCATION', point.name_ko, '<div id="shipping-minimap"><p class="shipping-empty">지도를 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p></div>')}
          ${panel('CHOKEPOINT DETAIL', '물량과 통항 여건', `
            <div class="shipping-observed-type-controls" role="tablist" aria-label="초크포인트 상세 정보">
              ${tabs.map(([key, label]) => `<button type="button" id="shipping-detail-tab-${key}" data-choke-detail-tab="${key}" role="tab" aria-selected="${key === activeTab}" aria-controls="shipping-detail-pane-${key}">${label}</button>`).join('')}
            </div>
            ${hasScenarios ? '<button type="button" class="shipping-secondary-control shipping-open-simulator" data-open-simulator>이 해협 봉쇄 시뮬레이션 →</button>' : ''}
            ${tabs.map(([key]) => `<div id="shipping-detail-pane-${key}" role="tabpanel" aria-labelledby="shipping-detail-tab-${key}"${key === activeTab ? '' : ' hidden'}></div>`).join('')}`)}
        </div>
        <details id="shipping-choke-appendix" style="margin-top:14px">
          <summary class="shipping-secondary-control">자료·방법 자세히 · 원자료 / 우회로 / 미포착 분석</summary>
          <div id="shipping-official-cargo"></div>
        </details>`;
      bindCommodityOverview(detail, point);
      const coverSlot = detail.querySelector('[data-choke-cover-detail]');
      insuranceReady.then(ins => {
        if (!ins || !coverSlot.isConnected) return;
        coverSlot.innerHTML = coverDetail(ins, point, chokepointCover(ins, point));
        // The close button belongs to the flow map's pop-up; here the card stays.
        coverSlot.querySelectorAll('[data-gflow-riskclose]').forEach(button => button.remove());
      });

      const mounted = new Set();
      const showTab = async key => {
        if (openId !== point.id) return;
        activeTab = key;
        shipSyncUrl('shipping_chokepoints', [openId, key]);
        detail.querySelectorAll('[data-choke-detail-tab]').forEach(button => button.setAttribute('aria-selected', String(button.dataset.chokeDetailTab === key)));
        tabs.forEach(([paneKey]) => { detail.querySelector(`#shipping-detail-pane-${paneKey}`).hidden = paneKey !== key; });
        if (mounted.has(key)) {
          activeCharts.filter(chart => chart.canvas && detail.querySelector(`#shipping-detail-pane-${key}`).contains(chart.canvas)).forEach(chart => chart.resize());
          return;
        }
        mounted.add(key);
        const pane = detail.querySelector(`#shipping-detail-pane-${key}`);
        if (key === 'volume') {
          // Published period averages first (where they exist), then the daily
          // AIS estimate -- two kinds of number, kept in separate sections.
          pane.innerHTML = `
            ${hasOfficial ? '<p class="shipping-panel-kicker">공식 발표 물량 · 기관 기간 평균</p><div data-volume-official></div>' : ''}
            <p class="shipping-panel-kicker"${hasOfficial ? ' style="margin-top:26px"' : ''}>AIS 통항 · 선종별 추정 화물중량 (일별)</p>
            ${trendOf(point).official_vs_ais?.status === 'ais_undercount_likely'
              ? '<p class="shipping-note"><strong>AIS 포착 커버리지 주의:</strong> 공식 발표와 괴리가 큽니다. 이 감소율을 실제 석유 감소율로 해석하지 마세요.</p>' : ''}
            ${renderObservedTypeComparison(point)}`;
          if (hasOfficial) renderCompactOfficialCargo(point, pane.querySelector('[data-volume-official]'));
          bindObservedTypeComparison(pane, point);
        }
        if (key === 'cargo') renderGlobalCargoInto(pane, point);
        if (key === 'conditions') {
          pane.innerHTML = `
            <p class="shipping-note"><strong>${escapeHtml(risk.primary_constraint_label_ko || '주요 제약')}:</strong> ${escapeHtml(risk.mechanism_ko || '제약 설명 없음')}</p>
            ${renderTransitAssessment(point.officialCargo?.transit_assessment)}
            ${bypassThreatensPoint(point) ? '<p class="shipping-note">후티 위협·우회로 사건 기록은 ‘자료·방법 자세히’에서 출처와 검토일을 확인하세요.</p>' : ''}`;
        }
      };
      detail.querySelectorAll('[data-choke-detail-tab]').forEach(button => button.addEventListener('click', () => showTab(button.dataset.chokeDetailTab)));
      detail.querySelector('[data-open-simulator]')?.addEventListener('click', () => openSimulatorFor(point.id));
      let appendixMounted = false;
      detail.querySelector('#shipping-choke-appendix').addEventListener('toggle', event => {
        if (!event.target.open || appendixMounted || openId !== point.id) return;
        appendixMounted = true;
        renderOfficialCargoInto(detail.querySelector('#shipping-official-cargo'), point);
      });

      detail.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      renderMiniMap(detail.querySelector('#shipping-minimap'), point);
      await showTab(activeTab);
    };

    cardEls.forEach(card => {
      const run = () => openDetail(card.dataset.chokepoint);
      card.addEventListener('click', run);
      card.addEventListener('keydown', event => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); run(); }
      });
    });

    const restorePoint = chokeSegs[0];
    if (restorePoint && points.some(p => p.id === restorePoint)) openDetail(restorePoint, chokeSegs[1]);

    bindPopovers(root);
    bindTabs(root);
  };

  // What each scenario KPI actually counts. Shown on click, because the labels
  // alone ("상업적 선복 갭") do not say which of several plausible things they
  // mean, and a permanent block of definitions would bury the numbers.
  const SCENARIO_METRIC_NOTES = {
    absorbed: ['추가 흡수 선복량', '봉쇄로 우회하거나 대기하면서 <strong>추가로 묶이는 선복량</strong>입니다. 같은 화물을 나르는 데 배가 더 오래 매여 있으니, 그만큼 시장에서 빠집니다. 선박이 사라지는 것이 아니라 회전이 느려지는 몫입니다.'],
    gap: ['상업적 선복 갭', '위 흡수량 중 <strong>예비 선복으로 흡수되지 못하고 남는 부족분</strong>입니다. 선사가 통상 유지하는 여유분을 넘어선 순간부터 운임에 압력이 생깁니다.'],
    backlog: ['기간 말 백로그', '분석 지평이 끝나는 시점에 <strong>아직 실려나가지 못한 화물</strong>입니다. 봉쇄가 풀려도 이 물량이 해소되기까지 시간이 더 걸립니다.'],
    trapped: ['선적 후 억류 DWT', '화물을 실은 채 통로 안쪽에 <strong>묶인 선복량</strong>입니다. 대표 선형 DWT로 환산한 값이며, AIS로 센 실제 척수가 아닙니다.'],
    insurance: ['보험 제외 DWT', '전쟁위험 보험·안전 정책 때문에 <strong>해당 구간에 투입할 수 없다고 가정한 선복량</strong>입니다. 관측이 아니라 시나리오 가정입니다.'],
    traffic: ['트래픽 변화', '영향 항로 전체에서 <strong>실제로 배송 가능한 화물 흐름의 변화율</strong>입니다. 필요 선복량 대비 실제 공급 가능량을 화물 기준으로 가중평균한 값입니다.']
  };

  const scenarioPresetControls = (preset, closureOptions, durationOptions) => {
    const closure = Math.round(Number(preset.closure_fraction || 0) * 100);
    const duration = Number(preset.duration_days);
    return {
      closure: closureOptions.includes(closure) ? closure : closureOptions[0],
      duration: durationOptions.includes(duration) ? duration : durationOptions.at(-1)
    };
  };

  const renderRerouteReceivers = (receivers, scenarioId, horizonDays = 28) => {
    const isRerouteRelevantScenario = /^(suez|bab_el_mandeb)_/.test(scenarioId);
    if (!isRerouteRelevantScenario || !asArray(receivers).length) return '';

    return `<details class="shipping-reroute-details">
      <summary>
        <span>
          <small>ROUTE RECEIVER</small>
          <strong>우회 항로 처리 역량</strong>
        </span>
        <span class="shipping-reroute-summary-value">${formatDWT(asArray(receivers).reduce((sum, item) => sum + Number(item.additional_service_capacity_dwt || 0), 0))}</span>
      </summary>
      <div class="shipping-reroute-details-body">
      ${asArray(receivers).map(recv => `
        <div class="shipping-reroute-receiver">
          <div class="shipping-reroute-receiver-title">${escapeHtml(recv.name_ko || recv.id)}</div>
          <div class="shipping-metric-grid shipping-reroute-metrics">
            ${recv.rerouted_cargo_tonnes_horizon ? `
              <div>
                <div>우회 출항 화물 (28일 누계)</div>
                <strong>${formatTonnes(recv.rerouted_cargo_tonnes_horizon)}</strong>
              </div>` : ''}
            ${recv.rerouted_in_transit_cargo_tonnes_horizon ? `
              <div>
                <div>기간 말 우회 항해 중 화물</div>
                <strong>${formatTonnes(recv.rerouted_in_transit_cargo_tonnes_horizon)}</strong>
              </div>` : ''}
            ${recv.additional_service_capacity_dwt ? `
              <div>
                <div>우회로 추가 필요 서비스 선복</div>
                <strong>${formatDWT(recv.additional_service_capacity_dwt)}</strong>
              </div>` : ''}
          </div>
          <p class="shipping-note">우회 출항 화물은 분석기간에 대체 경로로 출발시킨 누계이며, 기간 말 우회 항해 중 화물은 그중 ${formatNumber(horizonDays, 0)}일째 아직 도착하지 않은 재고입니다. 두 값을 더하면 안 됩니다.</p>
          ${asArray(recv.ship_type_breakdown).length ? `
            <div class="shipping-reroute-breakdown">
              <div>선종별 우회 서비스 영향</div>
              ${table(
                [{ label: '선종', align: 'left' }, { label: '우회 출항', align: 'right' }, { label: '기간 말 항해중', align: 'right' }, { label: '추가 서비스 선복', align: 'right' }, { label: '배송가능 흐름', align: 'right' }],
                asArray(recv.ship_type_breakdown).map(st => `<tr>
                  <td><span class="shipping-color-dot" style="background:${SHIP_TYPE_COLORS[st.ship_type] || SHIP_TYPE_COLORS.other}"></span>${escapeHtml(SHIP_TYPE_LABELS[st.ship_type] || st.ship_type)}</td>
                  <td style="text-align:right;font-size:13px">${formatTonnes(st.rerouted_cargo_tonnes_horizon)}</td>
                  <td style="text-align:right;font-size:13px">${formatTonnes(st.rerouted_in_transit_cargo_tonnes_horizon)}</td>
                  <td style="text-align:right;font-size:13px">${formatDwtWithTeu(st.additional_service_capacity_dwt, st.ship_type)}${finite(st.additional_service_capacity_pct_of_baseline) ? `<br><small style="color:#64748b">기준 서비스 대비 +${formatPct(st.additional_service_capacity_pct_of_baseline, 1)}</small>` : ''}</td>
                  <td style="text-align:right;font-size:13px" class="${Number(st.weighted_traffic_change_pct) < 0 ? 'negative-text' : ''}">${finite(st.weighted_traffic_change_pct) ? formatPct(st.weighted_traffic_change_pct, 1) : '—'}</td>
                </tr>`).join('')
              )}
              <p class="shipping-note">컨테이너도 이 엔진에서는 항로 주기 변화에 따른 필요 서비스 선복을 DWT-equivalent로 계산합니다. TEU는 선박 크기·적재 단위라 추가 필요 선복을 단순 TEU로 바꾸지 않습니다. 컨테이너 행의 괄호는 해당 대표 정기선 서비스의 기준 필요 선복 대비 증가율입니다.</p>
            </div>` : ''}
          ${recv.status === 'modelled_reroute_receiver_not_observed_traffic' && recv.warning_ko ? `
            <div class="shipping-reroute-warning">
              <strong>주의:</strong> ${escapeHtml(recv.warning_ko)}<br>
              <small>이 수치는 대표 항로의 시나리오 모델 결과이며, 희망봉의 실제 AIS 통항량·물리적 처리능력·실시간 선복량 관측값이 아닙니다.</small>
            </div>` : ''}
        </div>
      `).join('')}
      </div>
    </details>`;
  };

  const scenarioKpis = summary => `<div class="shipping-kpi-grid scenario-kpis">
    ${kpi('추가 흡수 선복량', formatDWT(summary.operational_capacity_absorbed_dwt), '우회 + 대기', { key: 'absorbed' })}
    ${kpi('상업적 선복 갭', formatDWT(summary.commercial_capacity_gap_dwt), '예비분 초과 부족', { key: 'gap' })}
    ${kpi('기간 말 백로그', formatTonnes(summary.backlog_cargo_tonnes_horizon), '미운송 화물', { key: 'backlog' })}
    ${kpi('선적 후 억류 DWT', formatDWT(summary.trapped_loaded_dwt), 'AIS 실제 척수 아님', { key: 'trapped' })}
    ${kpi('보험 제외 DWT', formatDWT(summary.insurance_excluded_dwt), '보험·안전 제약 가정', { key: 'insurance' })}
    ${kpi('트래픽 변화', formatPct(summary.weighted_traffic_change_pct, 1), '배송가능 흐름', { key: 'traffic' })}
  </div>
  <div class="shipping-metric-note" id="shipping-metric-note" hidden></div>`;

  const bindScenarioKpis = scope => {
    const note = scope.querySelector('#shipping-metric-note');
    if (!note) return;
    const cards = [...scope.querySelectorAll('.scenario-kpis [data-shipping-kpi]')];
    let open = null;
    cards.forEach(card => {
      const run = () => {
        const key = card.dataset.shippingKpi;
        open = open === key ? null : key;
        cards.forEach(c => c.classList.toggle('is-active', c.dataset.shippingKpi === open));
        if (!open) { note.hidden = true; return; }
        const [title, text] = SCENARIO_METRIC_NOTES[key] || [key, ''];
        note.innerHTML = `<strong>${escapeHtml(title)}</strong><p>${text}</p>`;
        note.hidden = false;
      };
      card.addEventListener('click', run);
      card.addEventListener('keydown', event => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); run(); }
      });
    });
  };

  // Fetches the scenario grid on first use and caches it, then renders. The
  // grid file is the large, simulator-only artifact split out of the main
  // screen data (see GRID_URL above), so list screens never pay for it.
  const renderScenarioSimulatorInto = (data, mount, chokepointId = null) => {
    if (!mount) return;
    mount.innerHTML = '<p class="shipping-empty">시나리오 격자를 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
    loadScenarioGrid(data)
      .then(grid => renderScenarioSimulatorBody(data, grid, mount, chokepointId))
      .catch(error => {
        mount.innerHTML = `<p class="shipping-empty">시나리오 격자 데이터를 불러오지 못했습니다: ${escapeHtml(error.message)}</p>`;
      });
  };

  const renderScenarioSimulatorBody = (data, grid, mount, chokepointId) => {
    const baseScenarios = data.ui.baseScenarios.filter(item =>
      !chokepointId || item.chokepoint_id === chokepointId);
    const closureOptions = asArray(grid.closure_pct_options);
    const durationOptions = asArray(grid.duration_day_options);
    const labels = data.ui_delivery_contract?.views?.chokepoint_detail?.labels_ko || {};

    if (!baseScenarios.length || !asArray(grid.rows).length) {
      mount.innerHTML = '<p class="shipping-empty">이 통로에 연결된 시나리오 격자 데이터가 없습니다.</p>';
      return;
    }

    const initial = baseScenarios.find(item => item.id === 'hormuz_effective_80pct_28d') || baseScenarios[0];
    const {closure: initialClosure, duration: initialDuration} = scenarioPresetControls(initial, closureOptions, durationOptions);

    mount.innerHTML = panel('SHOCK SIMULATOR', '봉쇄·통항제약 시뮬레이터', `
      <div class="shipping-callout warning"><strong>가정 기반 스트레스입니다.</strong> PortWatch 관측 신호와 물리 봉쇄율을 동일시하지 않습니다.</div>
        <div class="shipping-simulator-controls">
          <label>기준 시나리오
            <select id="shipping-scenario-preset" class="shipping-select">
              ${baseScenarios.map(item => `<option value="${escapeHtml(item.id)}"${item.id === initial.id ? ' selected' : ''}>${escapeHtml(item.name_ko || item.id)}</option>`).join('')}
            </select>
          </label>
          <label>${escapeHtml(labels.closure_pct || '실효 통행제약률')}
            <select id="shipping-closure-select" class="shipping-select">
              ${closureOptions.map(v => `<option value="${v}"${v === initialClosure ? ' selected' : ''}>${v}%</option>`).join('')}
            </select>
          </label>
          <label>${escapeHtml(labels.duration_days || '제약 지속일')}
            <select id="shipping-duration-select" class="shipping-select">
              ${durationOptions.map(v => `<option value="${v}"${v === initialDuration ? ' selected' : ''}>${v}일</option>`).join('')}
            </select>
          </label>
        </div>
        <div id="shipping-scenario-result"></div>`);

    const presetEl = mount.querySelector('#shipping-scenario-preset');
    const closureEl = mount.querySelector('#shipping-closure-select');
    const durationEl = mount.querySelector('#shipping-duration-select');
    const resultEl = mount.querySelector('#shipping-scenario-result');
    let scenarioChart = null;

    const update = () => {
      const row = asArray(grid.rows).find(item => item.base_scenario_id === presetEl.value
        && Number(item.closure_pct) === Number(closureEl.value)
        && Number(item.duration_days) === Number(durationEl.value));

      if (!row) {
        resultEl.innerHTML = '<p class="shipping-empty">선택한 조합의 사전 계산 결과가 없습니다.</p>';
        return;
      }
      if (scenarioChart) {
        scenarioChart.destroy();
        activeCharts = activeCharts.filter(chart => chart !== scenarioChart);
      }
      const breakdown = asArray(row.summary?.ship_type_breakdown);
      const lngSegments = asArray(row.summary?.cargo_segment_breakdown)
        .filter(item => item?.cargo_segment === 'lng');

      resultEl.innerHTML = `
        ${scenarioKpis(row.summary || {})}
        ${breakdown.length ? `
          <div class="shipping-chart-wrap" style="margin-top:18px"><canvas id="shipping-scenario-chart"></canvas></div>
          ${table(
            ['선종', { label: '영향 항로 배치 DWT', align: 'right' }, { label: '사용 불가 DWT', align: 'right' }, { label: '추가 흡수 / 세계 선대', align: 'right' }, { label: '28일 말 백로그', align: 'right' }, { label: '트래픽', align: 'right' }],
            breakdown.map(item => `<tr>
              <td><span class="shipping-color-dot" style="background:${SHIP_TYPE_COLORS[item.ship_type] || SHIP_TYPE_COLORS.other}"></span>${escapeHtml(SHIP_TYPE_LABELS[item.ship_type] || item.ship_type)}</td>
              <td style="text-align:right">${formatDwtWithTeu(item.affected_allocated_dwt_with_reserve, item.ship_type)}</td>
              <td style="text-align:right;font-weight:600">${formatDwtWithTeu(item.commercially_unavailable_dwt, item.ship_type)}<br><small style="color:#64748b">${formatPct(item.commercially_unavailable_pct_of_affected_allocated, 1)}</small></td>
              <td style="text-align:right">${formatPct(item.operational_capacity_absorbed_pct_of_relevant_global_type_fleet, 2)}</td>
              <td style="text-align:right">${formatTonnes(item.backlog_cargo_tonnes_horizon)}</td>
              <td style="text-align:right" class="negative-text">${formatPct(item.weighted_traffic_change_pct, 1)}</td>
            </tr>`).join('')
          )}` : '<p class="shipping-empty">이 조합에 영향받는 대표 선종이 없습니다.</p>'}
        ${lngSegments.length ? `<section class="shipping-lng-segment" aria-label="LNG 화물 세그먼트 영향">
          <div class="shipping-lng-segment-head">
            <div><span>CARGO SEGMENT</span><h3>LNG 운반선 서비스 영향</h3></div>
            <small>유조선 합계와 별도 표시</small>
          </div>
          ${lngSegments.map(item => `<div class="shipping-lng-segment-grid">
            <div><span>영향 항로 배치 DWT</span><strong>${formatDwtWithTeu(item.affected_allocated_dwt_with_reserve, item.ship_type)}</strong></div>
            <div><span>추가 흡수 선복량</span><strong>${formatDWT(item.operational_capacity_absorbed_dwt)}</strong></div>
            <div><span>기간 말 백로그</span><strong>${formatTonnes(item.backlog_cargo_tonnes_horizon)}</strong></div>
            <div><span>배송가능 흐름 변화</span><strong class="negative-text">${formatPct(item.weighted_traffic_change_pct, 1)}</strong></div>
          </div>
          <p class="shipping-note">LNG는 화물·서비스 세그먼트입니다. 무료 공개자료에는 LNG 전용 세계 선대 DWT가 없어, 탱커 세계 선대 비중이나 LNG 세계 선대 비율을 표시하지 않습니다.</p>
        </section>`).join('')}` : ''}
        <p class="shipping-note">${escapeHtml(labels.backlog_cargo_tonnes_horizon || '분석기간 말 미운송 화물')}입니다. 모든 값은 Python 엔진이 사전 계산한 ${formatNumber(row.horizon_days, 0)}일 격자 결과입니다.</p>
        ${renderRerouteReceivers(row.summary?.reroute_receivers, row.base_scenario_id, row.horizon_days)}`;

      if (breakdown.length) {
        scenarioChart = createChart(resultEl, 'shipping-scenario-chart', {
          type: 'bar',
          data: {
            labels: breakdown.map(item => SHIP_TYPE_LABELS[item.ship_type] || item.ship_type),
            datasets: [
              {
                label: '상업적 사용 가능 DWT',
                data: breakdown.map(item => (item.commercially_available_dwt || 0) / 1e6),
                backgroundColor: '#38bdf8',
                stack: 'availability'
              },
              {
                label: '상업적 사용 불가 DWT',
                data: breakdown.map(item => (item.commercially_unavailable_dwt || 0) / 1e6),
                backgroundColor: '#f87171',
                stack: 'availability'
              }
            ]
          },
          options: chartOptions({ unit: 'M DWT', stacked: true, legend: true })
        });
      }

      bindScenarioKpis(resultEl);
    };

    presetEl?.addEventListener('change', () => {
      const preset = baseScenarios.find(item => item.id === presetEl.value);
      if (preset) {
        const defaults = scenarioPresetControls(preset, closureOptions, durationOptions);
        closureEl.value = String(defaults.closure);
        durationEl.value = String(defaults.duration);
      }
      update();
    });
    [closureEl, durationEl].forEach(el => el?.addEventListener('change', update));
    update();
  };

  // Set by a chokepoint detail's "봉쇄 시뮬레이션" link: the top-level router
  // drops path segments, so the strait rides over in this instead.
  let pendingSimulatorChokepoint = null;

  let pendingSimulatorStep = null;
  const openSimulatorFor = (chokepointId, step = null) => {
    pendingSimulatorChokepoint = chokepointId;
    pendingSimulatorStep = step;
    document.querySelector('.dropdown a[data-target="shipping_simulator"]')?.click();
  };

  // Causal order: what the closure absorbs, what it does to a liner service,
  // and where the missing ships are pulled from.
  const SIMULATOR_STEPS = [
    ['absorb', '① 선복 흡수·백로그'],
    ['service', '② 정기 서비스 (TEU)'],
    ['cascade', '③ 캐스케이딩·역내 아시아'],
    ['fuel', '④ 연료·탄소 비용'],
    ['impact', '⑤ 영향 화물·수입국']
  ];

  const renderSimulator = (data, root) => {
    const withScenarios = new Set(data.ui.baseScenarios.map(item => item.chokepoint_id).filter(Boolean));
    const points = data.ui.chokepoints.filter(point => withScenarios.has(point.id));
    const segs = window.location.pathname.split('/').slice(2).filter(Boolean);
    let chokepointId = [pendingSimulatorChokepoint, segs[0]].find(id => points.some(point => point.id === id)) || points[0]?.id;
    pendingSimulatorChokepoint = null;
    let step = [pendingSimulatorStep, segs[1]].find(key => SIMULATOR_STEPS.some(([k]) => k === key)) || 'absorb';
    pendingSimulatorStep = null;

    root.innerHTML = pageShell('shipping_simulator', `
      <div class="shipping-sim-picker">
      <p class="shipping-panel-kicker shipping-sim-caption">해협</p>
      <div class="shipping-observed-window-controls shipping-sim-row" role="group" aria-label="해협 선택">
        ${points.map(point => `<button type="button" data-sim-chokepoint="${escapeHtml(point.id)}">${escapeHtml(point.name_ko || point.id)}</button>`).join('')}
      </div>
      </div>
      <div class="shipping-sim-picker">
      <p class="shipping-panel-kicker shipping-sim-caption">봉쇄가 번지는 순서</p>
      <div class="shipping-observed-type-controls shipping-sim-row" role="tablist" aria-label="시뮬레이션 단계">
        ${SIMULATOR_STEPS.map(([key, label]) => `<button type="button" role="tab" data-sim-step="${key}">${escapeHtml(label)}</button>`).join('')}
      </div>
      </div>
      <div class="shipping-sim-pane" data-sim-pane></div>`, data);

    const pane = root.querySelector('[data-sim-pane]');
    if (!points.length) {
      pane.innerHTML = '<p class="shipping-empty">시나리오가 연결된 해협이 없습니다.</p>';
      return;
    }
    const available = key => ({
      absorb: () => true,
      service: () => capeLoopRows(data, chokepointId).length > 0,
      cascade: () => cascadeApplies(data, chokepointId),
      fuel: () => fuelCostRows(data, chokepointId).length > 0,
      // 국가 쌍 교역 모델에 있는 해협만 (희망봉·외레순 제외)
      impact: () => !['cape_good_hope', 'oresund'].includes(chokepointId)
    })[key]();
    const unavailableTitle = key => key === 'fuel' && capeLoopRows(data, chokepointId).length
      ? 'EMSA MRV 연료 분포 수집 후 표시됩니다 (자료 대기)'
      : '이 해협에는 이 단계의 자료가 없습니다';

    const draw = () => {
      if (!available(step)) step = 'absorb';
      root.querySelectorAll('[data-sim-chokepoint]').forEach(button =>
        button.setAttribute('aria-pressed', String(button.dataset.simChokepoint === chokepointId)));
      root.querySelectorAll('[data-sim-step]').forEach(button => {
        const ok = available(button.dataset.simStep);
        button.disabled = !ok;
        button.title = ok ? '' : unavailableTitle(button.dataset.simStep);
        button.setAttribute('aria-selected', String(button.dataset.simStep === step));
      });
      const owned = activeCharts.filter(chart => chart.canvas && pane.contains(chart.canvas));
      owned.forEach(chart => { try { chart.destroy(); } catch (_) { /* already gone */ } });
      activeCharts = activeCharts.filter(chart => !owned.includes(chart));
      if (step === 'absorb') {
        // A fresh child per draw: a grid that resolves after the reader has
        // moved on writes into a detached node, not the new step.
        pane.innerHTML = '<div></div>';
        renderScenarioSimulatorInto(data, pane.firstElementChild, chokepointId);
      } else if (step === 'service') {
        pane.innerHTML = renderCapeLoopPanel(data, chokepointId);
      } else if (step === 'cascade') {
        pane.innerHTML = renderCascadePanel(data, chokepointId);
        bindTabs(pane); // '연료(벙커) 수요 보기' 링크
        bindCascadeChart(pane, data, chokepointId);
        bindCascadeMap(pane, data);
        attachBacktest(pane);
      } else if (step === 'impact') {
        pane.innerHTML = '<div></div>';
        renderImpactInto(data, pane.firstElementChild, chokepointId);
      } else {
        pane.innerHTML = '<div></div>';
        renderFuelCostInto(data, pane.firstElementChild, chokepointId);
      }
      shipSyncUrl('shipping_simulator', [chokepointId, step], { replace: true });
    };

    root.querySelectorAll('[data-sim-chokepoint]').forEach(button => button.addEventListener('click', () => {
      chokepointId = button.dataset.simChokepoint;
      draw();
    }));
    root.querySelectorAll('[data-sim-step]').forEach(button => button.addEventListener('click', () => {
      if (button.disabled) return;
      step = button.dataset.simStep;
      draw();
    }));
    draw();
  };

  const renderEnvironmentInto = (data, mount) => {
    if (!mount) return;
    const env = data.ui.environment;
    const allScenarios = asArray(env?.scenarios);
    const pathways = asArray(env?.pathways);

    if (!allScenarios.length || !pathways.length) {
      mount.innerHTML = '<p class="shipping-empty">환경규제 시나리오 데이터가 없습니다.</p>';
      return;
    }

    let activePathwayId = pathways.find(path => path.id === 'imo_adopted')?.id || pathways[0].id;
    let environmentCharts = [];
    const byPathway = id => allScenarios
      .filter(scenario => scenario.pathway_id === id)
      .sort((a, b) => Number(a.year) - Number(b.year));

    const draw = () => {
      environmentCharts.forEach(chart => chart.destroy());
      activeCharts = activeCharts.filter(chart => !environmentCharts.includes(chart));
      environmentCharts = [];
      const scenarios = byPathway(activePathwayId);
      const first = scenarios[0];
      const last = scenarios.at(-1);
      if (!first || !last) {
        mount.innerHTML = '<p class="shipping-empty">선택한 환경 경로의 산출값이 없습니다.</p>';
        return;
      }
      const latestBreakdown = asArray(last.ship_type_breakdown);
      const pathwayCards = pathways.map(path => {
        const rows = byPathway(path.id);
        const latest = rows.at(-1);
        const adopted = path.policy_status === 'official_adopted_path';
        return `<article class="shipping-pathway${path.id === activePathwayId ? ' is-active' : ''}"
          data-pathway="${escapeHtml(path.id)}" role="button" tabindex="0" aria-pressed="${path.id === activePathwayId}">
          <div class="shipping-pathway-head">
            <strong>${escapeHtml(path.name_ko || path.id)}</strong>
            ${badge(adopted ? '채택 경로' : '반사실 민감도', adopted ? 'observed' : 'neutral')}
          </div>
          <span class="shipping-pathway-sub">${escapeHtml(path.description_ko || '')}</span>
          <p class="shipping-pathway-value">${latest ? formatDWT(latest.effective_dwt_loss) : '—'}</p>
          <small>${latest ? `${latest.year}년 유효 DWT 손실` : '값 없음'}</small>
        </article>`;
      }).join('');

      mount.innerHTML = `
        <div class="shipping-callout warning"><strong>물리적 선대 감소가 아닙니다.</strong> ${escapeHtml(env.methodology_ko || '')}</div>
        ${panel('ENVIRONMENT PATHWAYS', '환경 규제 경로 비교', `<div class="shipping-pathway-grid">${pathwayCards}</div>`)}
        <div class="shipping-kpi-grid">
          ${kpi(`${last.year}년 유효 DWT 손실`, formatDWT(last.effective_dwt_loss), escapeHtml(last.pathway_name_ko || activePathwayId))}
          ${kpi('유효 용량 유지율', formatPct(last.effective_capacity_retention_rate * 100, 1), '대표 항로 모델 기준')}
          ${kpi('같은 서비스 추가 필요', formatDWT(last.additional_required_vs_baseline_dwt), '기준 서비스 유지 가정')}
          ${kpi('CII 감축 경로', formatPct(last.regulatory_inputs?.cii_reduction_vs_2019_pct, 2), `${last.year}년 · 2019년 대비`)}
        </div>
        <div class="shipping-grid two-columns">
          ${panel('CAPACITY OVER TIME', `${escapeHtml(last.pathway_name_ko || activePathwayId)} · 연도별 유효 선복량`, '<div class="shipping-chart-wrap"><canvas id="shipping-environment-chart"></canvas></div><p class="shipping-note">파란색은 서비스 가능한 DWT, 주황색은 감속·개조·퇴출 가정으로 잠식되는 서비스 상당 DWT입니다.</p>')}
          ${panel('SHIP TYPE IMPACT', `${last.year}년 선종별 유효 DWT 손실`, '<div class="shipping-chart-wrap"><canvas id="shipping-env-shiptype-chart"></canvas></div><p class="shipping-note">컨테이너·벌크·탱커 대표 항로의 엔진 합계이며 세계 선대 전체 예측이 아닙니다.</p>')}
        </div>
        ${panel('REGULATORY INPUTS', '연도별 규제 입력과 선복량 영향', table(
          ['연도', { label: 'CII 감축', align: 'right' }, { label: 'FuelEU 감축', align: 'right' }, { label: '유효 DWT 손실', align: 'right' }, { label: '같은 서비스 필요 DWT', align: 'right' }, '정책 상태'],
          scenarios.map(scenario => `<tr>
            <td>${formatNumber(scenario.year)}</td>
            <td style="text-align:right">${formatPct(scenario.regulatory_inputs?.cii_reduction_vs_2019_pct, 3)}</td>
            <td style="text-align:right">${formatPct(scenario.regulatory_inputs?.fueleu_ghg_intensity_reduction_vs_2020_pct, 1)}</td>
            <td style="text-align:right;font-weight:600;color:#fcd34d">${formatDWT(scenario.effective_dwt_loss)}</td>
            <td style="text-align:right">${formatDWT(scenario.same_service_required_dwt)}</td>
            <td>${badge(scenario.pathway_policy_status === 'official_adopted_path' ? '채택' : '반사실', scenario.pathway_policy_status === 'official_adopted_path' ? 'observed' : 'neutral')}</td>
          </tr>`).join('')
        ))}
        <p class="shipping-note">범위: ${escapeHtml(last.scope || '')}</p>
        ${asArray(env.warnings_ko).length ? panel('CAVEATS', '해석 시 주의', `<ul class="shipping-note" style="margin:0;padding-left:1.1rem;line-height:1.9">${env.warnings_ko.map(warning => `<li>${escapeHtml(warning)}</li>`).join('')}</ul>`) : ''}`;

      const capacityChart = createChart(mount, 'shipping-environment-chart', {
        type: 'bar',
        data: {
          labels: scenarios.map(scenario => String(scenario.year)),
          datasets: [
            { label: '유효 서비스 DWT', data: scenarios.map(scenario => scenario.effective_service_capacity_dwt / 1e6), backgroundColor: '#38bdf8', stack: 'dwt' },
            { label: '유효 DWT 손실', data: scenarios.map(scenario => scenario.effective_dwt_loss / 1e6), backgroundColor: '#fbbf24', stack: 'dwt' }
          ]
        },
        options: chartOptions({ unit: 'M DWT', stacked: true, legend: true })
      });
      const shipTypeChart = createChart(mount, 'shipping-env-shiptype-chart', {
        type: 'bar',
        data: {
          labels: latestBreakdown.map(item => SHIP_TYPE_LABELS[item.ship_type] || item.ship_type),
          datasets: [{
            label: '유효 DWT 손실',
            data: latestBreakdown.map(item => item.effective_dwt_loss / 1e6),
            backgroundColor: latestBreakdown.map(item => SHIP_TYPE_COLORS[item.ship_type] || SHIP_TYPE_COLORS.other),
            borderRadius: 5
          }]
        },
        options: chartOptions({ unit: 'M DWT' })
      });
      environmentCharts = [capacityChart, shipTypeChart].filter(Boolean);

      mount.querySelectorAll('[data-pathway]').forEach(card => {
        const run = () => {
          activePathwayId = card.dataset.pathway;
          draw();
        };
        card.addEventListener('click', run);
        card.addEventListener('keydown', event => {
          if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); run(); }
        });
      });
    };
    draw();
  };

  const renderNetZero = (data, root) => {
    root.innerHTML = pageShell('shipping_netzero', '<div id="shipping-environment-standalone"></div>', data);
    renderEnvironmentInto(data, root.querySelector('#shipping-environment-standalone'));
  };

  // The calculator lives in shipping-carbon.js; this only frames it.
  const renderCarbon = (data, root) => {
    root.innerHTML = pageShell('shipping_carbon', '<div id="shipping-carbon-standalone"></div>', data);
    const slot = root.querySelector('#shipping-carbon-standalone');
    if (window.ShippingCarbon) window.ShippingCarbon.render(slot);
    else slot.innerHTML = '<div class="shipping-error"><strong>탄소금융 모듈을 불러오지 못했습니다.</strong></div>';
  };

  // ------------------------------------------------------- intra-Asia monitor
  // Separate artifact (intra_asia_monitor.yml): PortWatch port calls and strait
  // transits for KR/CN/JP/TW/SEA. Observation only; the cascade model's
  // expectation sits beside it for comparison, never blended in.
  const INTRA_ASIA_URL = '/public/data/intra_asia_shipping_v1.json';
  const INTRA_ASIA_COLORS = ['#38bdf8', '#f87171', '#fbbf24', '#a78bfa', '#34d399'];
  let intraAsiaPromise = null;
  const loadIntraAsia = () => {
    intraAsiaPromise = intraAsiaPromise || fetch(INTRA_ASIA_URL, { cache: 'no-cache' })
      .then(response => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); })
      .catch(error => { intraAsiaPromise = null; throw error; });
    return intraAsiaPromise;
  };
  const ratioPct = ratio => finite(ratio) ? `${ratio >= 1 ? '+' : ''}${((ratio - 1) * 100).toFixed(1)}%` : '—';
  const ratioTone = ratio => !finite(ratio) ? '' : ratio < 0.95 ? 'negative-text' : ratio > 1.05 ? 'positive-text' : '';
  // Engine verdict on the latest 7-day YoY against the past year's weekly YoYs.
  const anomalyBadge = entry => {
    const a = entry?.anomaly;
    if (!a) return '';
    const range = `지난 1년 주간 전년 대비의 평소 범위(중앙값 ${formatNumber(a.median_yoy_pct, 1)}%, 표준편차 상당 ±${formatNumber(a.robust_sd_pct, 1)}%p) 밖 · z ${formatNumber(a.z, 1)}`;
    if (a.flag === 'unusual_low') return badge('이상 신호 ↓', 'alert', `최근 7일 전년 대비 ${formatNumber(a.latest_yoy_pct, 1)}% — ${range}`);
    if (a.flag === 'unusual_high') return badge('이상 신호 ↑', 'alert', `최근 7일 전년 대비 ${formatNumber(a.latest_yoy_pct, 1)}% — ${range}`);
    if (a.flag === 'holiday_affected') return badge('설 연휴 영향', 'estimated', '이번 주나 비교하는 전년 같은 주가 설 연휴 기간이라 전년 대비가 왜곡됩니다');
    return '';
  };
  const staleBadge = entry => entry.status === 'stale_fallback'
    ? ` ${badge('이전 자료', 'neutral', `이번 수집 실패 · ${entry.fetched_at ? formatDate(entry.fetched_at) : ''} 수집분`)}` : '';

  // "What moves in the boxes": Comtrade HS-2 mix per country pair (slow,
  // structural) shown under the origin's current PortWatch export trend (fast).
  const TRADE_MIX_URL = '/public/data/intra_asia_trade_mix_v1.json';
  const MIX_PORT_GROUP = { KOR: 'korea', CHN: 'china', HKG: 'china', JPN: 'japan', TWN: 'taiwan', SGP: 'southeast_asia', MYS: 'southeast_asia', IDN: 'southeast_asia', THA: 'southeast_asia', VNM: 'southeast_asia', PHL: 'southeast_asia' };
  let tradeMixPromise = null;
  const loadTradeMix = () => {
    tradeMixPromise = tradeMixPromise || fetch(TRADE_MIX_URL, { cache: 'no-cache' })
      .then(response => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); })
      .catch(error => { tradeMixPromise = null; throw error; });
    return tradeMixPromise;
  };
  const formatUsdShort = value => {
    if (!finite(value)) return '—';
    const n = Number(value);
    return n >= 1e9 ? `$${formatNumber(n / 1e9, 1)}B` : n >= 1e6 ? `$${formatNumber(n / 1e6, 0)}M` : `$${formatNumber(n)}`;
  };
  const formatPeriod = period => /^\d{6}$/.test(period || '') ? `${period.slice(0, 4)}.${period.slice(4)}` : '—';

  // Sea lanes (static, engine-generated with searoute) for the flow map.
  const LANES_URL = '/public/data/intra_asia_lanes_v1.json';
  let lanesPromise = null;
  const loadLanes = () => {
    lanesPromise = lanesPromise || fetch(LANES_URL, { cache: 'no-cache' })
      .then(response => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); })
      .catch(error => { lanesPromise = null; throw error; });
    return lanesPromise;
  };
  // Flow colour = the pair's largest container chapter.
  const MIX_CHAPTER_COLORS = { 85: '#38bdf8', 84: '#a78bfa', 39: '#34d399', 87: '#fbbf24' };
  const MIX_OTHER_COLOR = '#f472b6';
  const mixColor = hs2 => MIX_CHAPTER_COLORS[Number(hs2)] || MIX_OTHER_COLOR;
  const MIX_MAP = { W: 640, H: 600, lon0: 94, lon1: 144, lat0: -9, lat1: 40 };
  const mixX = lon => (lon - MIX_MAP.lon0) / (MIX_MAP.lon1 - MIX_MAP.lon0) * MIX_MAP.W;
  const mixY = lat => (MIX_MAP.lat1 - lat) / (MIX_MAP.lat1 - MIX_MAP.lat0) * MIX_MAP.H;
  const mixPoint = ([lon, lat]) => `${mixX(lon).toFixed(1)},${mixY(lat).toFixed(1)}`;

  const mixLandPaths = (geo, selectable, origin) => asArray(geo?.features).map(feature => {
    const ring = r => {
      if (!r.some(([lo, la]) => lo > MIX_MAP.lon0 - 10 && lo < MIX_MAP.lon1 + 10 && la > MIX_MAP.lat0 - 10 && la < MIX_MAP.lat1 + 10)) return '';
      return 'M' + r.map(mixPoint).join('L') + 'Z';
    };
    const g = feature.geometry || {};
    const d = g.type === 'Polygon' ? g.coordinates.map(ring).join('')
      : g.type === 'MultiPolygon' ? g.coordinates.map(poly => poly.map(ring).join('')).join('') : '';
    if (!d) return '';
    const iso3 = String(feature.id || '');
    const pickable = selectable.has(iso3);
    const fill = iso3 === origin ? '#0c4a6e' : pickable ? '#1e293b' : '#111827';
    return `<path d="${d}" fill="${fill}" stroke="#334155" stroke-width="0.6"${pickable ? ` data-mix-country="${escapeHtml(iso3)}" class="mix-country" style="cursor:pointer"><title>${escapeHtml(iso3)} — 클릭하면 이 나라에서 나가는 흐름</title></path>` : ' />'}`;
  }).join('');

  // Outside the box where a port label sits inside or next to it.
  const MIX_LABEL_SIDE = { korea_strait: 'left', taiwan_strait: 'left', luzon_strait: 'right', malacca: 'left' };
  const mixCorridorLabel = (corridor, [w, s, e, n]) => {
    const side = MIX_LABEL_SIDE[corridor.id];
    const midY = ((mixY(s) + mixY(n)) / 2 + 3).toFixed(1);
    const [x, anchor, y] = side === 'left' ? [mixX(w) - 4, 'end', midY]
      : side === 'right' ? [mixX(e) + 4, 'start', midY]
      : [mixX(w) + 3, 'start', (mixY(n) + 11).toFixed(1)];
    return `<text x="${x.toFixed(1)}" y="${y}" text-anchor="${anchor}" class="mix-corridor-label">${escapeHtml(corridor.name_ko)}</text>`;
  };

  // Hong Kong, Shenzhen and Kaohsiung crowd together: those two labels go left
  // (Hong Kong below, Shenzhen above) so they clear Taiwan's.
  const MIX_LABEL_OFFSET = { HKG: [-8, 13], CHN_S: [-8, -6] };
  const renderMixMap = ({ geo, lanes, pairs, origin, dest, countries, direction = 'out' }) => {
    const partnerOf = p => direction === 'in' ? p.origin : p.destination;
    const name = iso3 => countries.find(c => c.iso3 === iso3)?.name_ko || iso3;
    const selectable = new Set(countries.map(c => c.iso3));
    const lane = (a, b) => asArray(lanes?.lanes).find(l => (l.a === a && l.b === b) || (l.a === b && l.b === a));
    const rows = pairs.filter(p => (direction === 'in' ? p.destination : p.origin) === origin);
    const annual = p => p.container_core_usd_annualized ?? p.container_core_usd;
    const max = Math.max(1, ...rows.map(annual));
    // One path per engine leg: China pairs fan out to its north/south ports by
    // the engine's share; overland legs (Hong Kong <-> south China) are dotted.
    const legs = p => asArray(p.legs).length ? asArray(p.legs) : [{ a: p.origin, b: p.destination, share: 1 }];
    const flows = rows.map(p => legs(p).map(leg => {
      const l = lane(leg.a, leg.b);
      if (!l) return '';
      const path = l.a === leg.a ? l.path : [...l.path].reverse();
      const top = asArray(p.top_container_chapters)[0];
      const width = 1.2 + 7 * Math.sqrt(annual(p) * leg.share / max);
      const active = partnerOf(p) === dest;
      const split = leg.share < 1 ? ` · 이 경로 ${formatPct(leg.share * 100, 0)}` : '';
      return `<path d="M${path.map(mixPoint).join('L')}" fill="none" stroke="${mixColor(top?.hs2)}" stroke-width="${width.toFixed(1)}"${l.overland ? ' stroke-dasharray="2 4"' : ''}
        stroke-linecap="round" stroke-linejoin="round" opacity="${active ? 0.95 : 0.45}" data-mix-dest="${escapeHtml(partnerOf(p))}" style="cursor:pointer">
        <title>${escapeHtml(`${name(p.origin)} → ${name(p.destination)} · ${formatUsdShort(p.container_core_usd)} (${p.months_reported}개월${p.months_reported < 12 ? `, 연환산 ${formatUsdShort(annual(p))}` : ''}) · 1위 ${top?.name_ko || '—'}${split} · ${l.overland ? '육로·하천' : `해로 ${formatNumber(l.distance_nm)}nm`}`)}</title></path>`;
    }).join('')).join('');
    const corridors = asArray(lanes?.corridors).map(c => asArray(c.bboxes).map(([w, s, e, n], i) => `
      <rect x="${mixX(w).toFixed(1)}" y="${mixY(n).toFixed(1)}" width="${(mixX(e) - mixX(w)).toFixed(1)}" height="${(mixY(s) - mixY(n)).toFixed(1)}"
        fill="none" stroke="#64748b" stroke-dasharray="3 3" stroke-width="0.8" opacity="0.7" />
      ${i === 0 ? mixCorridorLabel(c, [w, s, e, n]) : ''}`).join('')).join('');
    const ports = asArray(lanes?.ports).map(p => {
      const [cx, cy] = [mixX(p.coordinates[0]), mixY(p.coordinates[1])];
      const role = p.iso3 === origin ? 'origin' : p.iso3 === dest ? 'dest' : '';
      const label = p.node && p.node !== p.iso3 ? `${name(p.iso3)}·${p.port_ko}` : name(p.iso3);
      return `<g data-mix-country="${escapeHtml(p.iso3)}" style="cursor:pointer">
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${role ? 6 : 4}" fill="${role === 'origin' ? '#38bdf8' : role === 'dest' ? '#fbbf24' : '#e2e8f0'}" stroke="#0b1220" stroke-width="1.5" />
        <text x="${(cx + (MIX_LABEL_OFFSET[p.node]?.[0] ?? 8)).toFixed(1)}" y="${(cy + (MIX_LABEL_OFFSET[p.node]?.[1] ?? 4)).toFixed(1)}" text-anchor="${MIX_LABEL_OFFSET[p.node] ? 'end' : 'start'}" class="mix-port-label${role ? ' is-active' : ''}">${escapeHtml(label)}</text>
        <title>${escapeHtml(`${name(p.iso3)} (${p.port_ko}) — 클릭하면 이 나라에서 나가는 흐름`)}</title></g>`;
    }).join('');
    const legend = [['85', '전기·전자'], ['84', '기계·컴퓨터'], ['39', '플라스틱'], ['87', '자동차·부품'], ['', '기타']]
      .map(([hs, label]) => `<span><i style="background:${hs ? mixColor(hs) : MIX_OTHER_COLOR}"></i>${label}</span>`).join('');
    return `
      <svg viewBox="0 0 ${MIX_MAP.W} ${MIX_MAP.H}" class="mix-map-svg" role="img" aria-label="${escapeHtml(name(origin))}${direction === 'in' ? '으로 들어오는' : '에서 나가는'} 컨테이너 화물 흐름">
        <rect width="${MIX_MAP.W}" height="${MIX_MAP.H}" fill="#0b1220" />
        ${mixLandPaths(geo, selectable, origin)}
        ${corridors}
        ${flows}
        ${ports}
      </svg>
      <div class="mix-legend"><span>선 색 = 1위 품목:</span>${legend}</div>
      <div class="mix-legend"><span>굵기 = 12개월 컨테이너 화물액</span><span>점선 상자 = 회랑</span><span>짧은 점선 = 육로·하천</span></div>`;
  };

  const renderPairDetail = (p, name, windowMonths) => {
    if (!p) return '<p class="shipping-empty">흐름을 고르면 그 국가 쌍의 추이가 나옵니다.</p>';
    return `
      <h3 class="mix-pair-title">${escapeHtml(name(p.origin))} → ${escapeHtml(name(p.destination))}</h3>
      <div class="shipping-kpi-grid mix-pair-kpis">
        ${kpi(`컨테이너 화물 (${formatNumber(p.months_reported)}개월)`, formatUsdShort(p.container_core_usd), `${formatPeriod(p.period_from)}–${formatPeriod(p.period_to)}${p.months_reported < windowMonths ? ` · 연환산 ${formatUsdShort(p.container_core_usd_annualized)}` : ''}`)}
        ${kpi('전체 교역 중 컨테이너', formatPct((p.class_share?.container_core || 0) * 100, 0), p.basis === 'mirror_destination_imports_cif' ? '도착국 수입 신고(미러)' : '출발국 수출 신고')}
        ${kpi('적재 컨테이너 (연, 추정)', finite(p.container_core_teu_est_annualized) ? `${formatTeuShort(p.container_core_teu_est_annualized)}` : '—', finite(p.container_core_t_est_annualized) ? `${formatNumber(p.container_core_t_est_annualized / 1e6, 1)}백만t · 무게 환산 ${formatPct((p.weight_coverage || 0) * 100, 0)}` : '무게 환산 불가')}
      </div>
      ${asArray(p.legs).length > 1 || asArray(p.legs).some(leg => /CHN_[NS]/.test(leg.a + leg.b)) ? `<p class="shipping-note">중국 구간: ${asArray(p.legs).map(leg => `${escapeHtml(/CHN_N/.test(leg.a + leg.b) ? '화북·화동(상하이)' : '화남(선전)')} ${formatPct(leg.share * 100, 0)}`).join(' · ')}${asArray(p.legs).some(leg => leg.a === 'HKG' || leg.b === 'HKG') ? ' — 홍콩↔화남은 육로·하천이라 해상 회랑에 넣지 않습니다.' : ''}</p>` : ''}
      <div class="shipping-chart-wrap mix-pair-chart"><canvas id="shipping-mix-pair-chart" role="img" aria-label="월별 컨테이너 화물액"></canvas></div>
      <div>${asArray(p.top_container_chapters).map(c => `<span class="shipping-chip" title="HS ${escapeHtml(c.hs2)}"><i class="mix-dot" style="background:${mixColor(c.hs2)}"></i>${escapeHtml(c.name_ko)} ${formatPct((c.share_of_container_core || 0) * 100, 0)}</span>`).join('')}</div>
      ${['HKG', 'SGP'].includes(p.origin) ? `<p class="shipping-note"><strong>재수출 주의:</strong> ${escapeHtml(name(p.origin))} 수출의 상당 부분은 다른 나라에서 들여와 다시 내보내는 재수출이라, 실제 원산지는 중국·말레이시아 등 다른 나라일 수 있습니다.</p>` : ''}
      <p class="shipping-note">월별 컨테이너 화물액(백만 달러, Comtrade 신고 기준)입니다. 가장 최근 달은 ${formatPeriod(p.period_to)}이고, 그 뒤의 흐름은 위 PortWatch 관측으로 봅니다.</p>`;
  };

  const chinaSplitText = split => {
    const share = split?.north_share;
    if (!share) return '—';
    const basis = Object.values(split.basis || {}).includes('config_default') ? ', 일부 가정값' : '';
    return `화북·화동 ${formatPct(share.exports * 100, 0)} : 화남 ${formatPct((1 - share.exports) * 100, 0)}${basis}`;
  };

  const renderCorridorPanel = (mix, monitor, name, data) => {
    const corridors = asArray(mix.corridors);
    if (!corridors.length) return '';
    const strait = id => asArray(monitor?.straits).find(s => s.id === id);
    const local = asArray(data?.container_cascade?.donor_trades).find(row => row.is_local);
    const totals = mix.totals || {};
    return panel('CORRIDOR EXPOSURE', '회랑 노출도 — 어느 바닷길에 무엇이 걸려 있나', `
      <div class="shipping-kpi-grid">
        ${kpi('11개국 역내 컨테이너 교역 (연)', formatUsdShort(totals.container_core_usd), 'Comtrade · 연환산')}
        ${kpi('적재 컨테이너 (연, 추정)', finite(totals.teu_est) ? formatTeuShort(totals.teu_est) : '—', finite(totals.teu_value_coverage) ? `무게를 환산한 쌍 기준 (금액의 ${formatPct(totals.teu_value_coverage * 100, 0)})` : '')}
        ${local ? kpi('모델: 역내 아시아 투입 선복', formatTeuShort(local.deployed_teu), '캐스케이딩 모델 기준선 · 선박 적재 칸 수') : ''}
      </div>
      <p class="shipping-note">왼쪽 두 값은 1년간 실제로 실린 화물(흐름)이고, 오른쪽은 그 항로에 배치된 선박의 적재 칸 수(재고)입니다. 한 칸이 1년에 여러 번 화물을 싣기 때문에 흐름이 선복보다 몇 배 큽니다. 환적 화물은 국가 간 교역 통계에 잡히지 않아 실제 항만 처리량보다 작습니다.</p>
      ${table(
      ['회랑', { label: '지나는 컨테이너 화물 (연)', align: 'right' }, { label: '적재 TEU (연, 추정)', align: 'right' }, { label: '역내 아시아 대비', align: 'right' }, '주요 품목', '주요 국가 쌍', { label: '지금 통항 (선복 전년 대비)', align: 'right' }],
      corridors.map(c => {
        const observed = c.strait_monitor_id ? strait(c.strait_monitor_id) : null;
        const ratio = observed?.metrics?.container_capacity_dwt?.ratio_yoy;
        return `<tr>
          <td style="font-weight:500;color:#f1f5f9">${escapeHtml(c.name_ko)}<br><small style="color:#64748b">국가 쌍 ${formatNumber(c.pairs)}개</small></td>
          <td style="text-align:right;font-weight:600">${formatUsdShort(c.container_core_usd)}</td>
          <td style="text-align:right">${finite(c.container_core_teu_est) ? formatTeuShort(c.container_core_teu_est) : '<small style="color:#64748b">무게 환산 불가</small>'}</td>
          <td style="text-align:right">${formatPct((c.share_of_intra_asia || 0) * 100, 0)}</td>
          <td>${asArray(c.top_chapters).slice(0, 3).map(ch => `<span class="shipping-chip">${escapeHtml(ch.name_ko)} ${formatPct(ch.share * 100, 0)}</span>`).join(' ')}</td>
          <td><small>${asArray(c.top_pairs).slice(0, 3).map(p => `${escapeHtml(name(p.origin))}→${escapeHtml(name(p.destination))}`).join('<br>')}</small></td>
          <td style="text-align:right">${observed ? `<span class="${ratioTone(ratio)}" style="font-weight:600">${ratioPct(ratio)}</span><br><small style="color:#64748b">${escapeHtml(observed.latest_date || '')} PortWatch</small>` : '<small style="color:#64748b">관측 지점 없음</small>'}</td>
        </tr>`;
      }).join('')
    )}<p class="shipping-note">국가마다 대표 항만 하나(부산·상하이·도쿄·가오슝 등)에서 바닷길을 계산해, 그 길이 지나는 회랑에 국가 쌍의 컨테이너 화물을 더했습니다. 한 흐름이 여러 회랑을 지나므로 비중 합은 100%를 넘습니다. 신고가 12개월에 못 미치는 쌍은 연환산해 더했습니다. 중국은 화북·화동(상하이)과 화남(선전) 두 항만으로 나눠, PortWatch 허브 항만(상하이·닝보·칭다오 : 선전·광저우)의 1년 평균 컨테이너 기항 비율(${escapeHtml(chinaSplitText(mix.china_split))})로 물량을 배분했고, 홍콩↔화남은 육로·하천이라 뺐습니다. TEU는 품목별 금액을 출발국의 HS 6단위 연간 수출 신고에서 구한 품목 단가($/kg)로 무게로 바꾼 뒤(대만은 다른 나라 중앙값), 적재 컨테이너 1TEU당 ${formatNumber(mix.tonnes_per_teu)}t(캐스케이딩 모델과 같은 가정)으로 나눈 연간 적재 물량입니다. 오른쪽은 같은 해협의 실제 통항 관측입니다 — 회랑이 막히거나 줄면 왼쪽 화물이 우회·지연 대상입니다.</p>`,
      badge('관측 + 계산', 'estimated', 'Comtrade 국가 쌍 × searoute 바닷길'))
      + asArray(mix.closures).map(c => panel('CORRIDOR CLOSURE', `${c.name_ko}이 막히면 — ${c.via_ko || '우회'}`, `
        <div class="shipping-kpi-grid">
          ${kpi('우회해야 하는 컨테이너 화물 (연)', formatUsdShort(c.affected_usd), finite(c.affected_teu) ? `적재 약 ${formatTeuShort(c.affected_teu)}` : '')}
          ${kpi('평균 추가 항해', `+${formatNumber(c.avg_extra_nm)}nm`, `편도 약 +${formatNumber(c.avg_extra_days, 1)}일 (${formatNumber(c.assumptions?.speed_kn)}노트)`)}
          ${kpi('더 필요한 선복', finite(c.extra_capacity_teu) ? formatTeuShort(c.extra_capacity_teu) : '—', finite(c.share_of_intra_asia_deployed_pct) ? `역내 아시아 투입 선복의 ${formatPct(c.share_of_intra_asia_deployed_pct, 1)}` : '')}
          ${c.stranded_usd ? kpi('우회로 없음', formatUsdShort(c.stranded_usd), '항만이 회랑 안에 있음') : ''}
        </div>
        <p class="shipping-note">이 회랑을 지나는 국가 쌍 구간마다 ${escapeHtml(c.via_ko || '우회')} 경로(searoute)로 다시 계산했습니다. 더 필요한 선복 = 연간 적재 TEU × 늘어난 항해일 ÷ 365 ÷ 적재율 ${formatPct((c.assumptions?.load_factor || 0) * 100, 0)} — 같은 화물을 같은 주기로 실으려면 바다 위에 더 있어야 하는 컨테이너 칸 수입니다. 항만 혼잡·보험·운임 변화와 화물이 다른 항로·항만으로 옮겨 가는 효과는 넣지 않았습니다. 대만해협은 우회 거리가 짧아(대만 동쪽으로 수백 해리) 선복 부족 자체는 작게 나옵니다 — 실제 봉쇄의 큰 비용은 대만 항만 접근, 보험·전쟁 위험 할증, 공급망 중단에서 나옵니다.</p>`,
        badge('시나리오 추정', 'estimated', 'Comtrade 국가 쌍 × searoute 우회로 × 가정 속도·적재율'))).join('');
  };

  const renderTradeMixInto = (mount, monitor, data) => {
    Promise.all([loadTradeMix(), loadLanes().catch(() => null), loadWorldGeo().catch(() => null)]).then(([mix, lanes, geo]) => {
      if (!mount.isConnected) return;
      const countries = asArray(mix.countries);
      const pairs = asArray(mix.pairs);
      const origins = countries.filter(c => pairs.some(p => p.origin === c.iso3));
      if (!origins.length) { mount.innerHTML = ''; return; }
      const name = iso3 => countries.find(c => c.iso3 === iso3)?.name_ko || iso3;
      const windowMonths = mix.window_months || 12;
      const exportsOf = iso3 => pairs.filter(p => p.origin === iso3).reduce((n, p) => n + (p.container_core_usd_annualized ?? p.container_core_usd ?? 0), 0);
      origins.sort((a, b) => exportsOf(b.iso3) - exportsOf(a.iso3));
      let origin = origins[0].iso3; // opens on the largest exporter
      let dest = null;
      let direction = 'out';
      const partnerOf = p => direction === 'in' ? p.origin : p.destination;
      const draw = () => {
        const annual = p => p.container_core_usd_annualized ?? p.container_core_usd;
        const rows = pairs.filter(p => (direction === 'in' ? p.destination : p.origin) === origin).sort((a, b) => annual(b) - annual(a));
        if (!rows.some(p => partnerOf(p) === dest)) dest = rows[0] ? partnerOf(rows[0]) : null;
        const selected = rows.find(p => partnerOf(p) === dest);
        const group = asArray(monitor?.port_groups).find(g => g.id === MIX_PORT_GROUP[origin]);
        const exportsNow = group?.metrics?.container_export_t;
        const old = mount.querySelector('#shipping-mix-pair-chart');
        if (old && typeof Chart !== 'undefined') Chart.getChart(old)?.destroy();
        mount.innerHTML = panel('WHAT MOVES IN THE BOXES', '무엇이 실리나 — 어디서 어디로 무엇을', `
          <div class="shipping-observed-window-controls shipping-sim-row" role="group" aria-label="출발국 선택">
            ${origins.map(c => `<button type="button" data-mix-origin="${escapeHtml(c.iso3)}" aria-pressed="${c.iso3 === origin}">${escapeHtml(c.name_ko)}</button>`).join('')}
          </div>
          <div class="shipping-observed-type-controls shipping-sim-row" role="group" aria-label="흐름 방향">
            <button type="button" data-mix-direction="out" aria-pressed="${direction === 'out'}">나가는 화물 (수출)</button>
            <button type="button" data-mix-direction="in" aria-pressed="${direction === 'in'}">들어오는 화물 (수입)</button>
          </div>
          ${group ? `<div class="shipping-callout"><strong>지금 (PortWatch, ${escapeHtml(group.latest_date || '—')} 기준):</strong> ${escapeHtml(group.name_ko)} 컨테이너 수출 톤 전년 대비 <span class="${ratioTone(exportsNow?.ratio_yoy)}">${ratioPct(exportsNow?.ratio_yoy)}</span>, 직전 4주 대비 <span class="${ratioTone(exportsNow?.ratio_vs_prior_28d)}">${ratioPct(exportsNow?.ratio_vs_prior_28d)}</span>.${group.id === 'southeast_asia' ? ' 동남아는 6개국 합계입니다.' : ''} 아래 상품 구성은 수개월 전 신고값입니다.</div>` : ''}
          ${lanes ? `<div class="mix-map-grid">
            <div class="mix-map">${renderMixMap({ geo, lanes, pairs, origin, dest, countries, direction })}</div>
            <div class="mix-pair">${renderPairDetail(selected, name, windowMonths)}</div>
          </div>` : ''}
          ${table(
            [direction === 'in' ? '출발국' : '도착국', { label: '컨테이너 화물 (최근 신고 12개월)', align: 'right' }, '주요 품목 (컨테이너 화물 중 비중)', { label: '기간·근거', align: 'right' }],
            rows.map(p => `<tr data-mix-dest="${escapeHtml(partnerOf(p))}" style="cursor:pointer"${partnerOf(p) === dest ? ' class="is-selected"' : ''}>
              <td style="font-weight:500;color:#f1f5f9">${escapeHtml(name(partnerOf(p)))}${p.status === 'stale_fallback' ? ` ${badge('이전 자료', 'neutral')}` : ''}<br><small style="color:#64748b">전체 교역 중 ${formatPct((p.class_share?.container_core || 0) * 100, 0)}</small></td>
              <td style="text-align:right;font-weight:600">${formatUsdShort(p.container_core_usd)}${p.months_reported < windowMonths ? `<br><small style="color:#fbbf24;font-weight:400">${formatNumber(p.months_reported)}개월치 · 연환산 ${formatUsdShort(annual(p))}</small>` : ''}</td>
              <td>${asArray(p.top_container_chapters).slice(0, 4).map(c => `<span class="shipping-chip" title="HS ${escapeHtml(c.hs2)}">${escapeHtml(c.name_ko)} ${formatPct((c.share_of_container_core || 0) * 100, 0)}</span>`).join(' ')}</td>
              <td style="text-align:right">${formatPeriod(p.period_from)}–${formatPeriod(p.period_to)}<br><small style="color:#64748b">${p.basis === 'mirror_destination_imports_cif' ? '도착국 수입 신고(미러)' : '출발국 수출 신고'}${p.months_reported < windowMonths ? ` · ${formatNumber(p.months_reported)}개월` : ''}</small></td>
            </tr>`).join('')
          )}
          <p class="shipping-note">${escapeHtml(mix.boundary_ko || '')} 컨테이너 화물은 HS 2단위 장 중 주로 컨테이너로 운송되는 공산품·소비재·식품만 더했고, 원유·석탄·광석·곡물 같은 벌크는 뺐습니다. 지도에서 나라를 누르면 출발국이 바뀌고, 선이나 표의 행을 누르면 그 국가 쌍의 추이가 나옵니다.</p>`,
          badge('공식 통계', 'observed', `UN Comtrade · ${formatDate(mix.generated_at)} 수집`))
          + renderCorridorPanel(mix, monitor, name, data);

        if (selected) {
          const monthly = asArray(selected.monthly_container_core_usd_m);
          const options = lineChartOptions(value => `$${formatNumber(value, 0)}M`, { legend: false, formatTick: value => `$${formatNumber(value, 0)}M` });
          createChart(mount, 'shipping-mix-pair-chart', {
            type: 'line',
            data: {
              labels: monthly.map(([period]) => `${period.slice(2, 4)}.${period.slice(4)}`),
              datasets: [solidLine('컨테이너 화물', monthly.map(([, value]) => value), mixColor(asArray(selected.top_container_chapters)[0]?.hs2))]
            },
            options
          });
        }
        mount.querySelectorAll('[data-mix-origin], .mix-map [data-mix-country]').forEach(el => el.addEventListener('click', () => {
          const next = el.dataset.mixOrigin || el.dataset.mixCountry;
          if (!origins.some(c => c.iso3 === next)) return;
          origin = next;
          draw();
        }));
        mount.querySelectorAll('[data-mix-direction]').forEach(el => el.addEventListener('click', () => {
          direction = el.dataset.mixDirection;
          dest = null;
          draw();
        }));
        mount.querySelectorAll('[data-mix-dest]').forEach(el => el.addEventListener('click', () => {
          dest = el.dataset.mixDest;
          draw();
        }));
      };
      draw();
    }).catch(() => {
      if (!mount.isConnected) return;
      mount.innerHTML = '<p class="shipping-empty">국가 쌍별 상품 구성(UN Comtrade)은 아직 수집 전입니다. 매주 수요일 갱신됩니다.</p>';
    });
  };

  // ------------------------------------------------- global container flows
  // The same engine output as the chokepoint cargo tab (global_trade_mix +
  // global_lanes), read by country: pick an economy, see where its container
  // cargo goes (or comes from), what it is and which corridors it crosses.
  // Flows are drawn origin -> destination on the shortest sea route between
  // one representative port per economy; ships may route otherwise (the
  // observed check says where) and transshipment at hubs is not modelled.
  const GFLOW_HUBS = { SGP: 'singapore', MYS_S: 'tanjung_pelepas', MYS_W: 'port_klang', KOR: 'busan', TWN: 'kaohsiung', HKG: 'hong_kong' };
  // The liner trades the container view is built around: region pairs, both
  // directions side by side. `lanes` = how many of a trade's port lanes the opening
  // map draws, so every trade shows instead of the intra-Asia legs that top a plain
  // ranking. The arctic pick opens the Northern Sea Route module in place.
  const ROUTE_PICKS = [
    { id: 'asia_na', label: '아시아 ↔ 북미 (태평양)', aName: '아시아', bName: '북미', a: 'east_asia', b: 'north_america', lanes: 6, color: '#38bdf8' },
    { id: 'asia_eu', label: '아시아 ↔ 유럽', aName: '아시아', bName: '유럽', a: 'east_asia', b: 'europe', lanes: 6, color: '#a78bfa' },
    { id: 'eu_na', label: '유럽 ↔ 북미 (대서양)', aName: '유럽', bName: '북미', a: 'europe', b: 'north_america', lanes: 5, color: '#34d399' },
    { id: 'asia_la', label: '아시아 ↔ 중남미', aName: '아시아', bName: '중남미', a: 'east_asia', b: 'latin_america', lanes: 3, color: '#fbbf24' },
    { id: 'na_la', label: '북미 ↔ 중남미', aName: '북미', bName: '중남미', a: 'north_america', b: 'latin_america', lanes: 3, color: '#fb923c' },
    { id: 'eu_la', label: '유럽 ↔ 중남미', aName: '유럽', bName: '중남미', a: 'europe', b: 'latin_america', lanes: 3, color: '#f472b6' },
    { id: 'eu_af', label: '유럽 ↔ 아프리카', aName: '유럽', bName: '아프리카', a: 'europe', b: 'africa', lanes: 3, color: '#c08457' },
    { id: 'asia_af', label: '아시아 ↔ 아프리카', aName: '아시아', bName: '아프리카', a: 'east_asia', b: 'africa', lanes: 3, color: '#a3e635' },
    { id: 'asia_me', label: '아시아 ↔ 중동', aName: '아시아', bName: '중동', a: 'east_asia', b: 'middle_east', lanes: 2, color: '#f87171' },
    { id: 'asia_sa', label: '아시아 ↔ 인도', aName: '아시아', bName: '인도', a: 'east_asia', b: 'south_asia', lanes: 2, color: '#2dd4bf' },
    { id: 'asia_oc', label: '아시아 ↔ 오세아니아', aName: '아시아', bName: '오세아니아', a: 'east_asia', b: 'oceania', lanes: 2, color: '#94a3b8' },
    { id: 'chn_eu', label: '중국 ↔ 유럽', aName: '중국', bName: '유럽', a: ['CHN'], b: 'europe' },
    { id: 'chn_us', label: '중국 ↔ 미국', aName: '중국', bName: '미국', a: ['CHN'], b: ['USA'] },
    { id: 'nea_sea', label: '동북아 ↔ 동남아', aName: '동북아', bName: '동남아', a: ['CHN', 'JPN', 'KOR', 'TWN', 'HKG'], b: ['SGP', 'MYS', 'IDN', 'THA', 'VNM', 'PHL'] },
    { id: 'arctic', label: '북극항로', arctic: true }
  ];
  const LINER_TRADES = ROUTE_PICKS.filter(x => x.lanes);
  const loadFuelMarket = lazyJson('/public/data/fueleu_market_v1.json');
  const loadCountryPorts = lazyJson('/public/data/country_ports_v1.json');
  const GFLOW_LABEL_NUDGE = { HKG: [-6, 12, 'end'], CHN_S: [-6, -4, 'end'], MYS_W: [-6, -3, 'end'], SGP: [6, 10, 'start'], NLD: [-6, -4, 'end'], BEL: [-6, 9, 'end'] };

  // Pannable world frame [lon0, lon0 + 360): every shape is drawn at its own
  // place and one world-width either side, so dragging up to a full width
  // wraps round instead of showing an empty edge.
  const GF_COPIES = [-360, 0, 360];
  // Zoom is part of the projection, not a stretched picture: the map is drawn again at
  // scale k, so lines and labels keep their size and crowded ports come apart.
  // ty = top of the frame in unzoomed map units. Each flow view owns one of these and
  // makes it current (gfView) while it draws.
  const GF_MAX_ZOOM = 8;
  const GF_FULL = { k: 1, ty: 0 };
  let gfView = GF_FULL; // back to full after each draw: other maps share these helpers
  const gfW = deg => deg / 360 * GMAP.W * gfView.k;
  const gfX = (lon, lon0) => gfW(lon - lon0);
  const gfY = lat => (gY(lat) - gfView.ty) * gfView.k;
  const gfClampTy = (ty, k) => Math.min(Math.max(ty, 0), GMAP.H - GMAP.H / k);
  // Zoom by factor f keeping the map point under (px, py) in place. Returns the new frame.
  const gfZoomAt = ({ k, ty, lon0 }, f, px, py) => {
    const k2 = Math.min(Math.max(k * f, 1), GF_MAX_ZOOM);
    return { k: k2, lon0: lon0 + px / GMAP.W * 360 * (1 / k - 1 / k2), ty: gfClampTy(ty + py / k - py / k2, k2) };
  };
  const gfWrap = (lon, lon0) => { let l = lon; while (l < lon0) l += 360; while (l >= lon0 + 360) l -= 360; return l; };
  const gflowPath = (path, dx, lon0) => {
    const shift = gfWrap(path[0][0], lon0) - path[0][0] + dx;
    return 'M' + path.map(([lo, la]) => `${gfX(lo + shift, lon0).toFixed(1)},${gfY(la).toFixed(1)}`).join('L');
  };

  const gflowLand = (geo, selectable, origin, lon0, risk = null) => asArray(geo?.features).filter(f => f.id !== 'ATA').map(feature => {
    const g = feature.geometry || {};
    const rings = (g.type === 'Polygon' ? g.coordinates : g.type === 'MultiPolygon' ? g.coordinates.flat() : [])
      // A ring that jumps across the antimeridian would smear over the map.
      .filter(r => r.every((pt, i) => i === 0 || Math.abs(pt[0] - r[i - 1][0]) < 180));
    if (!rings.length) return '';
    const d = GF_COPIES.map(dx => rings.map(r => gflowPath(r, dx, lon0) + 'Z').join('')).join('');
    const iso3 = String(feature.id || '');
    const pickable = selectable.has(iso3);
    const r = risk?.get(iso3);
    // A country listed only in part (Russia's Azov/Black Sea areas, Belarus south
    // of 52°30'N) is outlined, not filled: the whole polygon would overstate it.
    const fill = iso3 === origin ? '#0c4a6e' : r && !r.partial ? (r.tier >= 3 ? (pickable ? '#7a1b38' : '#66162f') : (pickable ? '#4c1d2a' : '#3b1621')) : r ? (pickable ? '#2a1c27' : '#1f1520') : pickable ? '#1e293b' : '#111827';
    const tip = r ? `<title>${escapeHtml(`전쟁위험 지정 (JWC) · ${r.label}${r.unscoped ? ' — 지정 범위는 회람으로 확인' : r.partial ? ' — 일부 지역만' : ''}\n눌러서 이유 보기`)}</title>` : '';
    return `<path d="${d}" fill="${fill}" stroke="${r ? '#9f1239' : '#334155'}" stroke-width="${r ? 0.7 : 0.4}"${r?.partial ? ' stroke-dasharray="2 1.5"' : ''}${r ? ` data-gflow-riskcountry="${escapeHtml(iso3)}"` : ''}${pickable ? ` data-gflow-country="${escapeHtml(iso3)}" class="mix-country"` : ''}>${tip}</path>`;
  }).join('');

  // ---- voyage box under the flow maps: distance, sailing days, round trip and
  // how often a ship leaves. Usual days = distance / speed + weather allowance, not a carrier schedule.
  // Container: page speed 16 kn; fast speed and port days from the capacity model's
  // deep-sea container routes (up to 18.5 kn, 8–10 port days a loop). Under 3,000 nm the
  // 4 port days and the 2,000 TEU ship are plain assumptions, stated on screen.
  const BOX_VOYAGE = { speedKn: 16, fastKn: 18.5, longNm: 3000, portDaysLong: 9, portDaysShort: 4, shipTeuLong: 10000, shipTeuShort: 2000, load: 0.8 };
  const seaDaysAt = (nm, kn) => nm / (kn * 24);
  // Weather allowance on sailing days, by lane, ship size and departure month: wave climatology
  // on the lane (sea_state_monthly_v1.json) -> speed loss. Lanes without wave data fall back to the
  // flat 5–10% voyage estimates usually add.
  const loadSeaState = lazyJson('/public/data/sea_state_monthly_v1.json');
  let seaState = null;
  let flowMonth = new Date().getMonth() + 1;
  // '이번 주': the forecast where the ship will be while it lasts, the month's climatology after
  // that. Collected on Mondays; an outdated file simply takes the choice off the page.
  const loadKrCoal = lazyJson('/public/data/korea_coal_v1.json');
  const loadBulkMonths = lazyJson('/public/data/bulk_trade_monthly_v1.json');
  const loadSeaWeek = lazyJson('/public/data/sea_state_weekly_v1.json');
  let seaWeek = null;
  let flowWeek = false;
  const weekUsable = () => !!seaState && Date.parse(seaWeek?.valid_to || '') > Date.now();
  const isWeek = () => flowWeek && weekUsable();
  const periodText = () => isWeek() ? '이번 주' : `${flowMonth}월`;
  const useSea = (month, week) => { seaState = month; seaWeek = week; };
  const SEA_FLAT = { typical: 0.05, rough: 0.10, hs: null };
  const seaMargin = (lane, ship, month = isWeek() ? 'week' : flowMonth, from = null) => {
    if (month === 'week') return weekMargin(lane, ship, from);
    const row = lane && ship && seaState?.lanes?.[lane.sea || (ship.startsWith('box') ? 'box' : 'bulk')]?.[lane.key || `${lane.a}|${lane.b}`];
    const c = seaState?.ships?.[ship];
    const k = asArray(seaState?.periods).indexOf(month);
    if (!row || !c || k < 0) return SEA_FLAT;
    const extra = cell => seaExtra(c, cell);
    // A part of the lane without wave data keeps the flat allowance.
    const share = row.c ?? 1;
    const mixed = (v, flat) => share * v + (1 - share) * flat;
    return { typical: mixed(extra(row.t[k]), SEA_FLAT.typical), rough: mixed(extra(row.r[k]), SEA_FLAT.rough), hs: row.hs[k], share };
  };
  const seaExtra = (c, [m1, m2]) => { const loss = Math.min(0.4, c[0] * m1 + c[1] * m2); return loss / (1 - loss); };
  // from = the port the ship leaves (a or b of the lane); without it, the mean of both directions.
  const weekMargin = (lane, ship, from) => {
    const usual = seaMargin(lane, ship, seaWeek.month);
    const row = lane && ship && seaWeek.lanes?.[lane.sea || (ship.startsWith('box') ? 'box' : 'bulk')]?.[lane.key || `${lane.a}|${lane.b}`];
    if (!row || usual.hs === null) return usual;
    const sides = from === lane.a ? [row.a] : from === lane.b ? [row.b] : [row.a, row.b];
    const mean = f => sides.reduce((t, x) => t + f(x), 0) / sides.length;
    const ahead = x => x[3] * seaExtra(seaState.ships[ship], x) + (1 - x[3]) * SEA_FLAT.typical;
    const waves = sides.filter(x => x[4] !== null);
    return {
      typical: mean(x => x[2] * ahead(x) + (1 - x[2]) * usual.typical), rough: usual.rough, share: usual.share,
      hs: waves.length ? waves.reduce((t, x) => t + x[4], 0) / waves.length : usual.hs, reach: mean(x => x[2]), lastWeek: row.h7, usual
    };
  };
  const usualDays = (nm, kn, lane, ship, month, from) => seaDaysAt(nm, kn) * (1 + seaMargin(lane, ship, month, from).typical);
  const roughDays = (nm, kn, lane, ship) => seaDaysAt(nm, kn) * (1 + seaMargin(lane, ship).rough);
  const boxShip = nm => nm >= BOX_VOYAGE.longNm ? 'box_long' : 'box_short';
  const boxDays = (lane, kn = BOX_VOYAGE.speedKn, month) => usualDays(lane.distance_nm, kn, lane, boxShip(lane.distance_nm), month);
  const preciseDays = d => formatNumber(d, d < 15 ? 1 : 0);
  // A liner sails to a published schedule: the days are fixed, so weather, a late start or a
  // detour shows up as extra speed and fuel, not as extra days (a tramp bulker does the reverse).
  // Schedule = the lane's year-average days at the page speed. Reference burn = that voyage.
  // Daily burn goes with the cube of the calm-water speed the ship must make.
  const linerDays = lane => Array.from({ length: 12 }, (_, i) => boxDays(lane, BOX_VOYAGE.speedKn, i + 1)).reduce((a, b) => a + b, 0) / 12;
  const linerCase = (lane, { extraNm = 0, lateDays = 0, margin } = {}) => {
    const plan = linerDays(lane);
    const planMargin = plan / seaDaysAt(lane.distance_nm, BOX_VOYAGE.speedKn) - 1;
    const days = plan - lateDays;
    if (!(days > 0)) return { days: 0, speedKn: Infinity, fuel: null, ok: false };
    const speedKn = (lane.distance_nm + extraNm) / (days * 24) * (1 + (margin ?? planMargin));
    return { days, speedKn, fuel: days / plan * Math.pow(speedKn / BOX_VOYAGE.speedKn, 3), ok: speedKn <= BOX_VOYAGE.fastKn };
  };
  // How much a lane's fuel swings over the year from weather alone (share of its yearly mean); null without wave data.
  const linerSwing = lane => {
    const ship = boxShip(lane.distance_nm);
    if (seaMargin(lane, ship).hs === null) return null;
    const list = Array.from({ length: 12 }, (_, i) => ({ month: i + 1, fuel: linerCase(lane, { margin: seaMargin(lane, ship, i + 1).typical }).fuel })).sort((a, b) => b.fuel - a.fuel);
    return { hi: list[0], lo: list[11], swing: list[0].fuel - list[11].fuel };
  };
  const pctChange = ratio => { const v = (ratio - 1) * 100; return `${v > 0.05 ? '+' : v < -0.05 ? '−' : ''}${formatNumber(Math.abs(v), Math.abs(v) < 10 ? 1 : 0)}%`; };
  const linerMonthStrip = (lane, baseFuelT) => {
    const ship = boxShip(lane.distance_nm);
    if (seaMargin(lane, ship).hs === null) return '<p class="shipping-note">이 항로는 파고 자료가 없어 월별 연료 차이를 계산하지 않았습니다.</p>';
    const list = Array.from({ length: 12 }, (_, i) => { const m = seaMargin(lane, ship, i + 1); return { month: i + 1, hs: m.hs, fuel: linerCase(lane, { margin: m.typical }).fuel }; });
    const [lo, hi] = [list.reduce((a, b) => b.fuel < a.fuel ? b : a), list.reduce((a, b) => b.fuel > a.fuel ? b : a)];
    const span = Math.max(hi.fuel - lo.fuel, 0.05); // full bar = 5 points, so a flat year looks flat
    const share = seaMargin(lane, ship).share ?? 1;
    const week = weekUsable() ? seaMargin(lane, ship, 'week') : null;
    const weekFuel = week?.usual ? linerCase(lane, { margin: week.typical }).fuel : null;
    const weekGap = weekFuel ? weekFuel - linerCase(lane, { margin: week.usual.typical }).fuel : 0;
    return `<h4 class="flow-liner-head">월별 연비 — 운항일수를 지킬 때 연료가 연평균보다 얼마나 더 드나</h4>
      <div class="flow-months${weekFuel ? ' has-week' : ''}" role="group" aria-label="출항 시기별 연료 증감">${weekFuel ? weekCell(pctChange(weekFuel), week.hs) : ''}${list.map(x => `<button type="button" data-flow-month="${x.month}" aria-pressed="${!isWeek() && x.month === flowMonth}" title="${x.month}월 평균 파고 ${formatNumber(x.hs, 1)}m">
        <small>${x.month}월</small><i style="height:${(6 + 26 * (x.fuel - lo.fuel) / span).toFixed(0)}px;background:${x.fuel > 1.0005 ? '#fbbf24' : '#34d399'}"></i><strong>${pctChange(x.fuel)}</strong><small>${formatNumber(x.hs, 1)}m</small></button>`).join('')}</div>
      ${weekFuel ? weekNote(week, Math.abs(weekGap) < 0.0005 ? `연료가 ${seaWeek.month}월 평년과 비슷합니다.` : `${seaWeek.month}월 평년보다 연료가 ${formatNumber(Math.abs(weekGap) * 100, 1)}%p ${weekGap > 0 ? '더' : '덜'} 듭니다.`) : ''}<p class="shipping-note">노란 막대 = 연평균보다 연료를 더 쓰는 달, 초록 = 덜 쓰는 달, 아래 숫자 = 항로 평균 파고. 가장 많이 드는 ${hi.month}월과 가장 적은 ${lo.month}월의 차이는 한 척 편도 약 ${formatNumber((hi.fuel - lo.fuel) * baseFuelT, 0)}t(${formatNumber((hi.fuel - lo.fuel) * 100, 1)}%p)입니다.${share < 0.9 ? ` 이 항로는 ${formatPct(share * 100, 0)} 구간만 파고 자료가 있어 나머지는 달마다 같다고 봤습니다. 그래서 실제 차이보다 작게 나올 수 있습니다.` : ''}</p>`;
  };
  // First cell of both strips, and the sentence that says what "this week" is made of.
  const weekCell = (value, hs) => `<button type="button" class="flow-week" data-flow-month="week" aria-pressed="${isWeek()}"><small>이번 주</small><strong>${value}</strong><small>${formatNumber(hs, 1)}m</small></button>`;
  const weekNote = (m, diff) => {
    const day = iso => { const d = new Date(iso); return `${d.getMonth() + 1}월 ${d.getDate()}일`; };
    return `<p class="shipping-note"><strong>이번 주 (${day(seaWeek.departure)} 출항 기준):</strong> ${diff} ${day(seaWeek.forecast_to)}까지의 파고 예보로 항해의 ${formatPct(m.reach * 100, 0)}를 계산하고, ${m.reach < 0.995 ? `나머지는 ${seaWeek.month}월 평년값을 썼습니다.` : '전 구간이 예보 기간 안에 있습니다.'} ${finite(m.lastWeek) ? `지난 7일 항로 평균 파고 ${formatNumber(m.lastWeek, 1)}m (${seaWeek.month}월 평년 ${formatNumber(m.usual.hs, 1)}m).` : ''} <small>자료: <a href="${escapeHtml(seaWeek.source?.url || '')}" target="_blank" rel="noopener">NOAA GFS-Wave</a>, 매주 월요일 갱신</small></p>`;
  };
  const monthSelect = () => `<label>출항 시기 <select class="shipping-select" data-flow-month-select>${weekUsable() ? `<option value="week"${isWeek() ? ' selected' : ''}>이번 주 (예보)</option>` : ''}${Array.from({ length: 12 }, (_, i) => `<option value="${i + 1}"${!isWeek() && i + 1 === flowMonth ? ' selected' : ''}>${i + 1}월</option>`).join('')}</select></label>`;
  // The lane's twelve months side by side; pressing one switches every duration on the page to it.
  const monthStrip = (nm, kn, lane, ship, from) => {
    if (seaMargin(lane, ship).hs === null) return '<p class="shipping-note">이 항로는 파고 자료가 없어 모든 달에 날씨 여유 5%(거칠면 10%)를 똑같이 넣었습니다.</p>';
    const list = Array.from({ length: 12 }, (_, i) => ({ month: i + 1, days: usualDays(nm, kn, lane, ship, i + 1), hs: seaMargin(lane, ship, i + 1).hs }));
    const [lo, hi] = [Math.min(...list.map(x => x.days)), Math.max(...list.map(x => x.days))];
    const digits = hi < 5 ? 2 : 1;
    const span = Math.max(hi - lo, lo * 0.08); // full bar = 8% longer, so a flat year looks flat
    const week = weekUsable() ? seaMargin(lane, ship, 'week', from) : null;
    const weekDays = week?.usual ? seaDaysAt(nm, kn) * (1 + week.typical) : null;
    const gap = weekDays ? weekDays - usualDays(nm, kn, lane, ship, seaWeek.month) : 0;
    return `<div class="flow-months${weekDays ? ' has-week' : ''}" role="group" aria-label="출항 시기별 통상 기간">${weekDays ? weekCell(`${formatNumber(weekDays, digits)}일`, week.hs) : ''}${list.map(x => `<button type="button" data-flow-month="${x.month}" aria-pressed="${!isWeek() && x.month === flowMonth}" title="${x.month}월 평균 파고 ${formatNumber(x.hs, 1)}m">
        <small>${x.month}월</small><i style="height:${(6 + 26 * (x.days - lo) / span).toFixed(0)}px"></i><strong>${formatNumber(x.days, digits)}일</strong><small>${formatNumber(x.hs, 1)}m</small></button>`).join('')}</div>
      ${weekDays ? weekNote(week, Math.abs(gap) < 0.05 ? `${seaWeek.month}월 평년과 비슷합니다.` : `${seaWeek.month}월 평년보다 약 ${formatNumber(Math.abs(gap), 1)}일 ${gap > 0 ? '깁니다' : '짧습니다'}.`) : ''}<p class="shipping-note">막대 = 출항월별 통상 편도 기간(막대 높이는 가장 짧은 달보다 늘어난 정도, 꽉 차면 8% 이상), 아래 숫자 = 항로 평균 파고. 가장 짧은 달 ${list.find(x => x.days === lo).month}월, 가장 긴 달 ${list.find(x => x.days === hi).month}월 (${formatNumber(hi - lo, digits)}일 차이). 달을 누르면 화면 전체가 그 달로 바뀝니다.${(c => c < 0.9 ? ` 이 항로는 ${formatPct(c * 100, 0)} 구간만 파고 자료가 있어, 나머지는 5%로 계산했습니다.` : '')(seaMargin(lane, ship).share ?? 1)}</p>`;
  };
  const seaNote = () => seaState ? `월별 바다 상황은 NOAA GFS-Wave(WAVEWATCH III) 파고 분석의 ${escapeHtml(seaState.window?.from || '')}~${escapeHtml(seaState.window?.to || '')} 평균(<a href="${escapeHtml(seaState.source?.url || '')}" target="_blank" rel="noopener">자료</a>)을 배 크기별 속도 손실로 바꾸고, 연평균이 항차 견적 관행(5%)과 맞도록 조정한 값입니다. 올해 예보가 아니라 평년값이며, 해류, 항로 변경, 바람·파도의 방향은 넣지 않았습니다.` : '';
  const bindMonths = (mount, redraw) => {
    const set = v => {
      const week = v === 'week', month = Number(v);
      if (week ? isWeek() || !weekUsable() : !(month >= 1 && month <= 12) || (!isWeek() && month === flowMonth)) return;
      flowWeek = week;
      if (!week) flowMonth = month;
      redraw();
    };
    mount.addEventListener('click', e => { const el = e.target.closest?.('[data-flow-month]'); if (el) set(el.dataset.flowMonth); });
    mount.addEventListener('change', e => { if (e.target.matches?.('[data-flow-month-select]')) set(e.target.value); });
  };
  const usualText = v => `약 ${formatNumber(v, v < 5 ? 1 : 0)}일`;
  const voyageCycle = (nm, kn, portDays, lane, ship) => 2 * usualDays(nm, kn, lane, ship) + portDays;
  // Published durations to hold the calculation against. Read as search excerpts, not full pages.
  const VOYAGE_REFS = {
    box: [
      { ends: ['IDN', 'KOR'], text: 'HMM 직항 부산 → 자카르타 약 7일 (2023년 발표, 한국–인도네시아 최단 서비스). 여러 항만을 들르는 노선은 더 걸립니다.', name: 'KED Global', url: 'https://www.kedglobal.com/logistics/newsView/ked202309260014' }
    ],
    bulk: [
      { from: 'SAU', to: /^KOR/, cls: /^vlcc$/, text: '라스타누라 → 부산 VLCC 통상 약 20일 (2024년)', name: 'S&P Global', url: 'https://spglobal.com/commodity-insights/en/news-research/latest-news/shipping/071124-waf-east-vs-pg-east-vlcc-premium-steepens-amid-bearish-market-conditions' },
      { from: 'USA_G', to: /^(KOR|JPN|CHN|TWN)/, cls: /^lng/, via: 'panama', text: '사빈패스 → 동북아 LNG선 파나마 경유 24일, 희망봉 경유 38일 (2023년)', name: 'S&P Global', url: 'https://www.spglobal.com/commodity-insights/en/news-research/latest-news/lng/112123-more-asia-bound-us-lng-cargoes-avoid-panama-canal-even-as-red-sea-concerns-rise' },
      { from: 'AUS_PHE', to: /^CHN/, cls: /^capesize$/, text: '호주 → 중국 철광석 왕복 30~35일', name: 'Drewry (Hellenic Shipping News)', url: 'https://www.hellenicshippingnews.com/commencement-of-operations-at-the-simandou-mine-unlocks-a-new-era-of-long-haul-iron-ore-flows/' },
      { from: 'GIN', to: /^CHN/, cls: /^capesize$/, text: '기니 → 중국 보크사이트 1항차 약 100일로 가정 (2025년). 이 화면의 왕복 일수보다 긴 것은 선적 대기를 넣지 않았기 때문으로 보입니다.', name: 'Hellenic Shipping News', url: 'https://www.hellenicshippingnews.com/guinea-china-bauxite-trade-takes-a-big-bite-of-2025-capesize-tonnage/' },
      { from: 'BRA_TUB', to: /^CHN/, cls: /^(capesize|vloc)$/, text: '브라질 → 중국 철광석 왕복 약 90일', name: 'Hellenic Shipping News', url: 'https://www.hellenicshippingnews.com/capesize-owners-opt-for-shorter-pacific-over-longer-brazil-trips-despite-contango/' }
    ]
  };
  const voyageRef = ref => ref ? `<p class="shipping-note flow-voyage-ref"><strong>공개 자료와 비교:</strong> ${escapeHtml(ref.text)} — <a href="${escapeHtml(ref.url)}" target="_blank" rel="noopener">${escapeHtml(ref.name)}</a></p>` : '';
  const dayText = v => formatNumber(v, v < 10 ? 1 : 0);
  const departureText = perYear => !(perYear > 0) ? '—' : perYear >= 365 ? `하루 약 ${formatNumber(perYear / 365, 1)}척` : `약 ${dayText(365 / perYear)}일에 1척`;
  // Detour lines for the corridors a lane crosses; corridors sharing one detour are merged.
  const detourDays = (lane, kn, corridorName, isDiverted) => {
    const rows = [];
    Object.entries(lane?.closure_detours || {}).forEach(([id, d]) => {
      if (!d.no_alternative && !(d.extra_nm > 0)) return;
      const same = rows.find(x => d.no_alternative ? x.d.no_alternative : x.d.extra_nm === d.extra_nm);
      if (same) same.ids.push(id); else rows.push({ d, ids: [id] });
    });
    if (!rows.length) return '';
    return `<p class="shipping-note"><strong>막히면 늘어나는 기간 (편도):</strong> ${rows.sort((a, b) => (b.d.extra_nm || 0) - (a.d.extra_nm || 0)).map(({ d, ids }) => {
      const label = escapeHtml(ids.map(corridorName).join('·'));
      const now = ids.some(isDiverted) ? ' <small style="color:#fbbf24">(지금 통항 감소)</small>' : '';
      return d.no_alternative ? `${label} 우회로 없음${now}` : `${label} +${formatNumber(d.extra_nm)}nm · +${dayText(seaDaysAt(d.extra_nm, kn))}일${now}`;
    }).join(' / ')}</p>`;
  };
  // A country's exports and imports are drawn together, told apart by colour. `view` is 'both',
  // 'out' or 'in'; a flow is picked by `out:CHN` / `in:CHN`.
  const FLOW_DIRS = [{ id: 'out', name: '나가는 화물 (수출)', short: '수출', color: '#38bdf8' }, { id: 'in', name: '들어오는 화물 (수입)', short: '수입', color: '#fb923c' }];
  const flowDir = id => FLOW_DIRS.find(d => d.id === id);
  const dirOf = (p, iso3) => p.destination === iso3 ? 'in' : 'out';
  const inDirection = (p, iso3, view) => (view !== 'in' && p.origin === iso3) || (view !== 'out' && p.destination === iso3);
  const flowKey = (p, iso3) => dirOf(p, iso3) === 'in' ? `in:${p.origin}` : `out:${p.destination}`;
  const dirChip = id => `<i class="mix-dot" style="background:${flowDir(id).color}"></i><small style="color:#94a3b8">${flowDir(id).short}</small> `;
  const dirToggle = (attr, view, amount) => `<div class="shipping-observed-type-controls shipping-sim-row" role="group" aria-label="선 색: 수출과 수입">
      ${FLOW_DIRS.map(d => `<button type="button" data-${attr}="${d.id}" aria-pressed="${view === 'both' || view === d.id}" title="${view === d.id ? '누르면 수출·수입을 함께 봅니다' : `누르면 ${d.short}만 봅니다`}"><i class="mix-dot" style="background:${d.color}"></i>${d.name} ${escapeHtml(amount(d.id))}</button>`).join('')}
      <small style="color:#94a3b8">${view === 'both' ? '누르면 그쪽만 봅니다' : '한 번 더 누르면 함께 봅니다'}</small></div>`;
  const nextDirection = (view, id) => view === id ? 'both' : id;
  // Exports and imports on one sea lane would hide each other: set them side by side.
  const sideShift = (segments, sg, width) => {
    if (!sg.dir || !segments.some(x => x.lane === sg.lane && x.dir && x.dir !== sg.dir)) return '';
    const path = sg.lane.path, a = path[0], b = path[path.length - 1];
    const [dx, dy] = [b[0] - a[0], a[1] - b[1]], len = Math.hypot(dx, dy) || 1, off = (sg.dir === 'out' ? 1 : -1) * Math.min(3.5, width / 2 + 0.6);
    return ` transform="translate(${(-dy / len * off).toFixed(1)},${(dx / len * off).toFixed(1)})"`;
  };
  const flowVoyageBox = ({ title, hint, tiles, months = '', rows = '', notes = '' }) => `<section class="flow-voyage" aria-label="항차 정보">
      <h3 class="mix-pair-title">${escapeHtml(title)} — 항차·거리·기간</h3>
      ${hint ? `<p class="shipping-note" style="margin-top:0">${escapeHtml(hint)}</p>` : ''}
      <div class="shipping-kpi-grid mix-pair-kpis">${tiles}</div>${months}${rows}${notes}</section>`;

  // Wheel, pinch and +/- zoom, and drag to move, for both flow maps. While the pointer is
  // busy the drawn group is only moved and scaled; the map is redrawn when it settles, so
  // clicks keep hitting what is on screen. At full view the page scrolls on past the map.
  const bindMapView = (mapEl, view, { getLon0, setLon0, redraw }) => {
    const svg = mapEl.querySelector('.gflow-map-svg');
    const group = svg?.querySelector('[data-gflow-pan]');
    if (!svg || !group) return;
    const drawn = { k: view.k, ty: view.ty, lon0: getLon0() };
    let now = { ...drawn };
    let timer = null;
    const preview = () => {
      const z = now.k / drawn.k;
      group.setAttribute('transform', `translate(${((drawn.lon0 - now.lon0) / 360 * GMAP.W * now.k).toFixed(2)},${((drawn.ty - now.ty) * now.k).toFixed(2)}) scale(${z.toFixed(4)})`);
    };
    const commit = () => {
      clearTimeout(timer);
      if (!svg.isConnected) return; // something else already redrew the map
      view.k = now.k; view.ty = now.ty;
      setLon0(gfWrap(now.lon0, -180));
      redraw();
    };
    const at = (x, y) => { const r = svg.getBoundingClientRect(); return [(x - r.left) / r.width * GMAP.W, (y - r.top) / r.height * GMAP.H]; };
    svg.style.touchAction = view.k > 1 ? 'none' : 'pan-y';
    svg.addEventListener('wheel', e => {
      const px = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1);
      const next = gfZoomAt(now, Math.exp(-Math.min(Math.max(px, -240), 240) * (e.ctrlKey ? 0.01 : 0.002)), ...at(e.clientX, e.clientY));
      if (Math.abs(next.k - now.k) < 1e-6) return; // already at the limit: let the page scroll
      e.preventDefault();
      now = next;
      preview();
      clearTimeout(timer);
      timer = setTimeout(commit, 140);
    }, { passive: false });
    const pointers = new Map();
    let moved = false;
    const centre = () => { const v = [...pointers.values()]; return [v.reduce((t, q) => t + q.x, 0) / v.length, v.reduce((t, q) => t + q.y, 0) / v.length]; };
    const spread = () => { const [q, r] = [...pointers.values()]; return r ? Math.hypot(q.x - r.x, q.y - r.y) : 0; };
    const move = e => {
      if (!pointers.has(e.pointerId)) return;
      const [x0, y0] = centre(), d0 = spread();
      const first = pointers.get(e.pointerId);
      pointers.set(e.pointerId, { ...first, x: e.clientX, y: e.clientY });
      if (!moved && pointers.size < 2 && Math.hypot(e.clientX - first.sx, e.clientY - first.sy) <= 5) return;
      const [x1, y1] = centre(), d1 = spread();
      // The first step past the threshold catches up with the pointer.
      const [fx, fy] = moved || pointers.size > 1 ? [x0, y0] : [first.sx, first.sy];
      moved = true;
      const r = svg.getBoundingClientRect();
      now.lon0 -= (x1 - fx) / r.width * 360 / now.k;
      now.ty = gfClampTy(now.ty - (y1 - fy) / r.height * GMAP.H / now.k, now.k);
      if (d0 > 0 && d1 > 0) now = gfZoomAt(now, d1 / d0, ...at(x1, y1));
      preview();
    };
    const up = e => {
      pointers.delete(e.pointerId);
      if (pointers.size) return;
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', up);
      if (moved) commit();
    };
    svg.addEventListener('pointerdown', e => {
      if (e.button !== 0) return;
      if (!pointers.size) {
        moved = false;
        window.addEventListener('pointermove', move);
        window.addEventListener('pointerup', up);
        window.addEventListener('pointercancel', up);
      }
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY });
    });
    // A drag is not a click on whatever it ended over.
    svg.addEventListener('click', e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
    svg.parentElement.insertAdjacentHTML('beforeend', `<div class="gflow-zoom" role="group" aria-label="지도 크기">
      <button type="button" data-gflow-zoom="in" aria-label="확대"${view.k >= GF_MAX_ZOOM ? ' disabled' : ''}>+</button>
      <button type="button" data-gflow-zoom="out" aria-label="축소"${view.k <= 1 ? ' disabled' : ''}>−</button>
      ${view.k > 1 ? '<button type="button" data-gflow-zoom="reset" aria-label="전체 보기">전체</button>' : ''}</div>`);
    svg.parentElement.querySelectorAll('[data-gflow-zoom]').forEach(el => el.addEventListener('click', () => {
      const f = { in: 1.7, out: 1 / 1.7, reset: 0 }[el.dataset.gflowZoom];
      now = gfZoomAt(now, f, GMAP.W / 2, GMAP.H / 2);
      commit();
    }));
  };

  // Country picker for both flow views: regions first, then that region's countries.
  const countryToggle = (countries, groups, groupOf, origin, openGroup, attr) => {
    const used = groups.filter(g => countries.some(c => groupOf(c) === g.id));
    const open = used.some(g => g.id === openGroup) ? openGroup : null;
    const row = (label, html) => `<div class="shipping-observed-type-controls shipping-sim-row gflow-picks" role="group" aria-label="${label}"><small class="gflow-pick-label">${label}</small>${html}</div>`;
    return row('국가', used.map(g => `<button type="button" data-${attr}-group="${escapeHtml(g.id)}" aria-expanded="${g.id === open}">${escapeHtml(g.name_ko)} <small>${countries.filter(c => groupOf(c) === g.id).length}</small></button>`).join(''))
      + (open ? row('', countries.filter(c => groupOf(c) === open).map(c => `<button type="button" data-${attr}-country-pick="${escapeHtml(c.iso3)}" aria-pressed="${c.iso3 === origin}">${escapeHtml(c.name_ko)}</button>`).join('')) : '');
  };

  // ---- war-risk insurance on a cargo-flow map: one layer for the container and the bulk view.
  // It owns the map overlay (listed seas and countries, strait rings, tier key, click card), the
  // insurance panel and the insurance-only mode. Each view hands in `cargo`, its own volumes:
  //   noun, scope(), rows() -> [{ lane, o, d, label, v, ... }], fmt(rows), corridorRows(), years(area),
  //   ends(lane) -> ISO3 of its two ports, missing(iso3), intro, note.
  let flowInsuranceOnly = false; // survives the container/bulk switch, reset when the page opens
  const pointInRing = (x, y, ring) => ring.reduce((inside, [x1, y1], i) => {
    const [x2, y2] = ring[(i || ring.length) - 1];
    return (y1 > y) !== (y2 > y) && x < (x2 - x1) * (y - y1) / (y2 - y1) + x1 ? !inside : inside;
  }, false);
  // Does a sea lane enter the area? Checked every quarter degree along the lane.
  const pathEnters = (path, ring) => path.some(([x0, y0], i) => {
    const [x1, y1] = path[i + 1] || [x0, y0];
    const n = Math.max(1, Math.ceil(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0)) / 0.25));
    for (let k = 0; k <= n; k++) if (pointInRing(gfWrap(x0 + (x1 - x0) * k / n, -180), y0 + (y1 - y0) * k / n, ring)) return true;
    return false;
  });
  const warRiskLayer = ({ ins, countryName, corridorName, cargo }) => {
    const jwc = ins?.jwc || {};
    const areas = asArray(jwc.areas).filter(a => a.listed);
    const seas = areas.filter(a => asArray(a.sea_polygon).length > 2);
    const areaOfCountry = iso3 => areas.find(a => asArray(a.countries_iso3).includes(iso3));
    // A run that could not read the circular's country list leaves it empty: fall back to the
    // countries kept per area, outlined only, because how much of each is listed is then unknown.
    const named = asArray(jwc.listed_countries);
    const countries = new Map((named.length ? named : areas.flatMap(a => asArray(a.countries_iso3).map(iso3 => ({ iso3, name_en: iso3, partial: true, unscoped: true }))))
      .map(c => [c.iso3, { ...c, tier: areaOfCountry(c.iso3)?.cover_tier || 2, label: countryName(c.iso3) || RISK_COUNTRY_KO[c.iso3] || c.name_en }]));
    const listedCorridors = new Set(asArray(ins?.corridors).filter(c => asArray(c.jwc_listed_areas).length).map(c => c.id));
    const has = !!(countries.size || seas.length);
    let show = true;
    let pick = null;   // { area, iso3, lon, lat }
    let saved = null;  // what to go back to when insurance-only closes
    let fresh = false; // the card was just opened by a click
    const only = () => flowInsuranceOnly && has;
    const on = () => has && (show || only());

    // ---- which cargo passes an area. With an outline: its lane crosses a strait of the area or enters
    // the outline. Without one: cargo of the area's own countries.
    const laneAreas = new WeakMap();
    const areasOfLane = lane => {
      if (!lane) return new Set();
      if (!laneAreas.has(lane)) laneAreas.set(lane, new Set(seas.filter(a => asArray(a.corridors).some(id => asArray(lane.corridors).includes(id)) || pathEnters(asArray(lane.path), a.sea_polygon)).map(a => a.id)));
      return laneAreas.get(lane);
    };
    const callsAt = (area, isos) => !seas.includes(area) && isos.some(iso3 => asArray(area.countries_iso3).includes(iso3));
    const inArea = (r, area) => areasOfLane(r.lane).has(area.id) || callsAt(area, [r.o, r.d]);
    const biggest = (rows, n = 3) => {
      const sums = new Map();
      rows.forEach(r => { const k = sums.get(r.label) || []; k.push(r); sums.set(r.label, k); });
      return [...sums.entries()].map(([label, list]) => ({ label, list, v: list.reduce((s, r) => s + r.v, 0) })).sort((a, b) => b.v - a.v).slice(0, n)
        .map(x => `${escapeHtml(x.label)} ${cargo.fmt(x.list, true)}`).join(' · ');
    };
    const cargoLines = ({ area, iso3 }) => {
      const rows = cargo.rows();
      const scope = ` <small style="color:#94a3b8">(${escapeHtml(cargo.scope())})</small>`;
      const out = [];
      if (iso3) {
        const label = escapeHtml(countries.get(iso3)?.label || iso3);
        const [go, come] = [rows.filter(r => r.o === iso3), rows.filter(r => r.d === iso3)];
        const why = cargo.missing(iso3);
        out.push(`<strong>${label}의 바다 ${cargo.noun}</strong>${scope}: ${go.length || come.length
          ? `나감 <strong>${go.length ? cargo.fmt(go) : '없음'}</strong> · 들어옴 <strong>${come.length ? cargo.fmt(come) : '없음'}</strong><br><small>많은 순: ${biggest([...go, ...come])}</small>`
          : why ? '' : '이 조건에 해당하는 화물 없음'}${why ? `${go.length || come.length ? '<br>' : ''}<small>${escapeHtml(why)}</small>` : ''}`);
      }
      const hit = rows.filter(r => inArea(r, area));
      out.push(`<strong>${seas.includes(area) ? '이 해역을 지나는' : '이 해역 국가를 드나드는'} ${cargo.noun}</strong>${scope}: ${hit.length ? `<strong>${cargo.fmt(hit)}</strong><br><small>많은 순: ${biggest(hit)}</small>` : '이 조건에 해당하는 화물 없음'}`);
      return out;
    };

    // ---- what passes now: AIS of the area's straits, then the year against the shortest-route model.
    const CHOKE_KO = { bosporus: '보스포루스' };
    const METRIC_KO = { tanker: '탱커', all: '전체', container: '컨테이너' };
    const fmtOfficial = o => !o?.value ? '' : `${escapeHtml(o.publisher || '')} ${escapeHtml(o.period || '')} ${o.unit === 'barrels_per_day' ? `하루 ${formatNumber(o.value / 1e4, 0)}만 배럴` : formatNumber(o.value)}`;
    const transitLines = area => {
      const ais = asArray(area?.signals?.ais).filter(a => finite(a.latest_yoy_pct));
      const aisHtml = ais.length ? `<strong>지금 통항</strong> <small style="color:#94a3b8">(PortWatch AIS 7일 평균, 전년 대비)</small>: ${ais.map(a => `${escapeHtml(CHOKE_KO[a.chokepoint_id] || corridorName(a.chokepoint_id))} ${escapeHtml(METRIC_KO[a.metric] || '')} <strong style="color:${a.latest_yoy_pct <= -50 ? '#fbbf24' : '#cbd5e1'}">${a.latest_yoy_pct > 0 ? '+' : ''}${formatNumber(a.latest_yoy_pct, 1)}%</strong>${a.official?.value ? ` · 공식 추정 ${fmtOfficial(a.official)}` : ''}`).join(' · ')}${ais.some(a => a.latest_yoy_pct <= -90 && a.official?.value) ? ' <small style="color:#94a3b8">— AIS를 끄고 지나는 배가 많아 AIS 수치가 실제보다 크게 낮게 보임</small>' : ''}` : '';
      const years = cargo.years(area);
      return [aisHtml, years ? `<strong>${ais.length ? '1년 통항' : '지금 통항'}</strong> <small style="color:#94a3b8">(최근 1년, 최단 항로 대비)</small>: ${years}` : ''].filter(Boolean);
    };

    // ---- map pieces
    const seaSvg = lon0 => !on() ? '' : `<defs><pattern id="gf-risk-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#f87171" fill-opacity="0.10" /><line x1="0" y1="0" x2="0" y2="6" stroke="#f87171" stroke-width="1.4" stroke-opacity="0.55" /></pattern></defs>${
      seas.map(a => GF_COPIES.map(dx => `<path d="${gflowPath(a.sea_polygon, dx, lon0)}Z" fill="url(#gf-risk-hatch)" stroke="${coverTier(a.cover_tier).color}" stroke-width="${a.cover_tier >= 3 ? 1.3 : 0.8}" stroke-dasharray="3 2" stroke-opacity="0.85" data-gflow-riskarea="${escapeHtml(a.id)}" style="cursor:pointer"><title>${escapeHtml(`전쟁위험 지정 해역 (JWC): ${a.name_ko}${a.polygon_basis === 'circular' ? ' — 회람 좌표 기준' : ' — 개략 경계'} · 눌러서 이유 보기`)}</title></path>`).join('')).join('')}`;
    const isListed = id => on() && listedCorridors.has(id);
    const boxSvg = (corridors, lon0) => asArray(corridors).map(c => asArray(c.bboxes).map(([w, s, e, n]) => GF_COPIES.map(dx => {
      const x0 = gfX(gfWrap(w, lon0) + dx, lon0), hot = isListed(c.id);
      return `<rect x="${x0.toFixed(1)}" y="${gfY(n).toFixed(1)}" width="${gfW(e - w).toFixed(1)}" height="${(gfY(s) - gfY(n)).toFixed(1)}" fill="none" stroke="${hot ? '#f87171' : '#64748b'}" stroke-dasharray="2 2" stroke-width="${hot ? 1.2 : 0.6}" opacity="${hot ? 0.9 : 0.7}"><title>${escapeHtml(c.name_ko + (hot ? ' · 전쟁위험 지정 해역(JWC)에 걸침' : ''))}</title></rect>`;
    }).join('')).join('')).join('');
    // Corridor boxes are under a degree wide: a ring marks the ones in a JWC listed area.
    const ringSvg = (corridors, lon0) => asArray(corridors).filter(c => isListed(c.id) && asArray(c.bboxes).length).map(c => {
      const [w, s, e, n] = c.bboxes[0];
      return GF_COPIES.map(dx => `<circle cx="${gfX(gfWrap((w + e) / 2, lon0) + dx, lon0).toFixed(1)}" cy="${gfY((s + n) / 2).toFixed(1)}" r="11" fill="#f87171" fill-opacity="0.12" stroke="#f87171" stroke-width="1.6" stroke-dasharray="3 2" pointer-events="none" />`).join('');
    }).join('');
    // The tier key, and the explanation pointing at where the map was clicked.
    const overlayHtml = lon0 => {
      if (!on()) return '';
      const key = `<div class="gflow-tierkey" aria-label="전쟁위험 보험 단계"><strong>전쟁위험 보험 단계</strong>${COVER_TIERS.map(t => `<div><i style="background:${t.tier === 1 ? '#1e293b' : t.tier === 2 ? '#4c1d2a' : t.tier === 3 ? '#7a1b38' : '#7f1d1d'};border-color:${t.color}"></i><b>${t.tier}</b> ${escapeHtml(t.short)}</div>`).join('')}</div>`;
      if (!pick?.area) return key;
      const x = gfX(gfWrap(pick.lon, lon0), lon0) / GMAP.W * 100;
      const y = gfY(pick.lat) / GMAP.H * 100;
      if (x > 100 || y < 0 || y > 100) return key; // zoomed or moved away from it
      return `${key}<div class="gflow-riskpop${y < 45 ? ' is-below' : ''}" data-gflow-riskpop style="left:${x.toFixed(2)}%;top:${y.toFixed(2)}%">${riskAreaCard(ins, pick.area, pick.iso3, pick.iso3 ? (countries.get(pick.iso3)?.label || pick.iso3) : '', [...cargoLines(pick), ...transitLines(pick.area)].join('</li><li style="margin:2px 0">'))}</div>`;
    };
    const controlsHtml = () => !has ? '' : `<div class="shipping-observed-type-controls shipping-sim-row" role="group" aria-label="전쟁위험 보험 표시" style="margin-bottom:6px">
        <small class="gflow-pick-label">보험</small>
        ${only() ? '' : `<button type="button" data-gflow-risk aria-pressed="${show}">${show ? '보험상 분쟁 지역 끄기' : '보험상 분쟁 지역 보기'}</button>`}
        <button type="button" data-gflow-insonly aria-pressed="${only()}">${only() ? '보험만 보기 끄기 — 원래 화면으로' : '보험만 보기'}</button></div>`;
    const legendHtml = () => {
      if (!on()) return '';
      const list = [...countries.values()];
      const swatch = (style, text) => `<span><i style="${style}"></i>${text}</span>`;
      return `<div class="mix-legend">${named.length
        ? swatch('background:#4c1d2a;border:1px solid #9f1239', `지정 국가 ${formatNumber(list.filter(c => !c.partial).length)}곳 (진할수록 높은 단계)`) + swatch('background:#2a1c27;border:1px dashed #9f1239', `일부 지역만 ${formatNumber(list.filter(c => c.partial).length)}곳`)
        : swatch('background:#2a1c27;border:1px dashed #9f1239', `지정 해역 관련 국가 ${formatNumber(list.length)}곳 (나라별 지정 범위는 이번 자료에 없음)`)}${swatch('background:repeating-linear-gradient(45deg,rgba(248,113,113,.6) 0 2px,transparent 2px 5px);border:1px dashed #f87171', '지정 해역')}${listedCorridors.size ? swatch('background:rgba(248,113,113,.15);border:1px dashed #f87171;border-radius:50%', '지정 해역에 걸친 해협') : ''}<span>JWC ${escapeHtml(jwc.circular || '')} · 해역이나 국가를 누르면 보험 설명과 지나는 화물</span></div>`;
    };
    const onlyMap = (geo, lon0, corridors) => `${controlsHtml()}<div class="cascade-map-wrap gflow-map-wrap"><svg viewBox="0 0 ${GMAP.W} ${GMAP.H}" class="cascade-map-svg gflow-map-svg" role="img" aria-label="전쟁위험 보험 지정 해역과 국가">
        <rect width="${GMAP.W}" height="${GMAP.H}" fill="#0b1220" />
        <g data-gflow-pan>${seaSvg(lon0)}${gflowLand(geo, new Set(), null, lon0, countries)}${ringSvg(corridors, lon0)}</g>
      </svg>${overlayHtml(lon0)}</div>${legendHtml()}`;

    // ---- text: a callout for the chosen lanes, and the panel.
    const noteFor = lanes => {
      const ids = [...new Set(lanes.flatMap(l => asArray(l?.corridors)))];
      const known = new Set(ids.flatMap(id => jwcAreasFor(ins, id).map(a => a.id)));
      const more = areas.filter(a => !known.has(a.id)).map(area => lanes.some(l => areasOfLane(l).has(area.id)) ? { area, via: '바닷길이 이 해역 안을 지남' }
        : lanes.some(l => l && callsAt(area, cargo.ends(l))) ? { area, via: '이 해역 국가의 항만에 들름' } : null).filter(Boolean);
      return jwcNote(ins, ids, corridorName, more);
    };
    const panelHtml = () => {
      if (!ins?.jwc) return '';
      const rows = cargo.rows();
      const through = areas.map(area => ({ area, hit: rows.filter(r => inArea(r, area)) })).map(x => ({ ...x, v: x.hit.reduce((s, r) => s + r.v, 0) })).sort((a, b) => b.v - a.v);
      const any = rows.filter(r => areas.some(a => inArea(r, a)));
      const areaName = id => asArray(jwc.areas).find(a => a.id === id)?.name_ko || id;
      const unlisted = asArray(jwc.areas).filter(a => !a.listed);
      const straits = cargo.corridorRows().map(c => ({ ...c, areas: asArray(asArray(ins.corridors).find(x => x.id === c.id)?.jwc_listed_areas) }))
        .sort((a, b) => (b.areas.length - a.areas.length) || (b.v - a.v));
      return panel('MARINE WAR RISK', `해운보험 — 전쟁위험 지정 해역과 지나는 ${cargo.noun}`, `
        <p class="shipping-note" style="margin-top:0">로이즈 시장 합동전쟁위원회(JWC)가 지정한 해역에 들어가는 배는 보통 보험사에 미리 알리고 추가 전쟁위험 보험료를 따로 냅니다. ${cargo.intro}</p>
        <div class="shipping-kpi-grid">
          ${kpi('지정 해역', `${formatNumber(areas.length)}곳`, jwcSource(ins).replace(/<[^>]+>/g, '').replace('원문 PDF ↗', '').replace(/[\s·]+$/, ''))}
          ${kpi('지정 해역을 지나는 화물', any.length ? cargo.fmt(any, true) : '없음', `${cargo.scope()} · 여러 해역을 지나도 한 번만 셈`)}
          ${kpi('보험료율', '공개 자료 없음', '선박마다 보험사와 따로 협의')}
        </div>
        <h3 class="bunker-subhead" style="margin-top:16px">지정 해역별 지나는 화물</h3>
        ${table(['지정 해역', '보험 단계', { label: '지나는 화물', align: 'right' }, '많은 순'], through.map(({ area, hit }) => `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(area.name_ko)}${seas.includes(area) ? '' : '<br><small style="color:#64748b">이 해역 국가를 드나드는 화물</small>'}</td>
          <td style="white-space:nowrap"><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${coverTier(area.cover_tier).color};margin-right:6px"></span>${coverTier(area.cover_tier).tier}단계</td>
          <td style="text-align:right;font-weight:600">${hit.length ? cargo.fmt(hit) : '<small style="color:#64748b">자료에 잡힌 화물 없음</small>'}</td><td><small>${biggest(hit, 2)}</small></td></tr>`).join(''))}
        <h3 class="bunker-subhead" style="margin-top:16px">해협·회랑별</h3>
        ${table(['해협·회랑', '전쟁위험 지정 해역', { label: '지나는 화물', align: 'right' }, { label: '지금 실제 통항', align: 'right' }, '피해 가면'],
          straits.map(c => `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(c.name)}</td>
            <td>${c.areas.length ? `<span style="color:#f87171;font-weight:600">지정</span> <small>${escapeHtml(c.areas.map(areaName).join(', '))}</small>` : '<small style="color:#64748b">해당 없음</small>'}</td>
            <td style="text-align:right;font-weight:600">${c.amount}</td>
            <td style="text-align:right">${c.observed || '<small style="color:#64748b">관측 없음</small>'}</td>
            <td>${c.detour || '<small style="color:#64748b">—</small>'}</td></tr>`).join(''))}
        <h3 class="bunker-subhead" style="margin-top:16px">전쟁위험 보험의 단계</h3>
        <div class="shipping-table-wrap"><table class="shipping-table compact-table"><tbody>
          ${COVER_TIERS.map(t => {
            const here = areas.filter(a => (a.cover_tier || 2) === t.tier);
            return `<tr><td style="white-space:nowrap;vertical-align:top"><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${t.color};margin-right:6px"></span><strong>${t.tier}. ${escapeHtml(t.name)}</strong></td>
              <td><small>${escapeHtml(t.text)}</small>${here.length ? `<br><span style="color:#f1f5f9">${here.map(a => escapeHtml(a.name_ko)).join(' · ')}</span>` : t.tier === 1 ? '<br><span style="color:#cbd5e1">대만해협·말라카·파나마·지브롤터 등</span>' : ''}</td></tr>`;
          }).join('')}
        </tbody></table></div>
        <p class="shipping-note">2단계는 JWC 회람에서, 3단계는 공식 신호로 매주 자동 판정합니다: 1년 안의 공식 사건(IMO·JMIC 기록), AIS 통항 7일 평균이 전년 대비 −50% 아래로 2주 지속, 또는 1년 통항이 최단 항로 모델의 1/3 미만. 편집 판단으로 정한 곳(흑해)은 그렇게 표시합니다. 4단계는 자동으로 정하지 않습니다.</p>
        <details class="cascade-details"><summary>지정 해역 ${formatNumber(areas.length)}곳과 회람 원문 발췌</summary>
          ${areas.map(a => `<p class="shipping-note"><strong>${escapeHtml(a.name_ko)}</strong> <small style="color:#64748b">'${escapeHtml(a.matched_keyword || '')}'</small><br><small>…${escapeHtml(a.excerpt || '')}…</small></p>`).join('')}
          ${named.length ? `<p class="shipping-note"><strong>회람에 이름이 나온 국가 ${formatNumber(named.length)}곳</strong> (지도에 붉게 표시): ${named.map(c => `${escapeHtml(RISK_COUNTRY_KO[c.iso3] || c.name_en)}${c.partial ? '<sup>*</sup>' : ''}`).join(', ')}<br><small style="color:#64748b">* 특정 해역·항만·해상시설만 지정된 것으로 보이는 곳. 회람 원문으로 확인.</small></p>`
            : '<p class="shipping-note">이번 수집에서 회람의 국가 목록을 받지 못했습니다. 지도에는 해역마다 정리해 둔 국가를 점선으로 표시했고, 나라 전체가 지정됐다는 뜻은 아닙니다.</p>'}
          ${unlisted.length ? `<p class="shipping-note">이번 회람에서 찾지 못한 해역: ${escapeHtml(unlisted.map(a => a.name_ko).join(', '))}</p>` : ''}
        </details>
        <p class="shipping-note">지정 여부는 회람 원문에서 해역·국가 이름을 찾아 판정했습니다(발췌로 확인). 지정은 '추가 보험료 협의 대상'이라는 뜻이고 요율이 아닙니다. 해협별 실제 전쟁위험 보험료율과 P&I 요율은 공개 공식 자료가 없어 넣지 않았습니다. 해역별 화물은 최단 바닷길이 지정 해역의 해협을 지나거나 그 경계 안에 들어가는 화물을 더한 값이고, 실제로 그 길로 갔다는 뜻은 아닙니다. 경계가 개략인 해역은 어림값입니다. ${cargo.note}</p>`,
        badge('공개 회람 + 계산', 'estimated', `JWC ${jwc.circular || ''} · 매주 토요일 확인`));
    };

    // view: { frame() -> { lon0, k, ty }, redraw(), redrawAll(), save(), restore(state), picksCountry }
    const bind = (el, view) => {
      el.querySelector('[data-gflow-risk]')?.addEventListener('click', () => { show = !show; view.redraw(); });
      el.querySelector('[data-gflow-insonly]')?.addEventListener('click', () => {
        if (only()) {
          flowInsuranceOnly = false;
          pick = saved?.pick || null;
          if (saved) view.restore(saved.state);
          saved = null;
        } else {
          saved = { pick, state: view.save() };
          flowInsuranceOnly = true;
        }
        const button = view.redrawAll();
        button?.focus?.({ preventScroll: true });
        button?.scrollIntoView?.({ block: 'nearest' });
      });
      el.querySelector('[data-gflow-riskclose]')?.addEventListener('click', e => { e.stopPropagation(); pick = null; view.redraw(); });
      const popEl = el.querySelector('[data-gflow-riskpop]');
      if (popEl) {
        popEl.addEventListener('pointerdown', e => e.stopPropagation());
        const wrap = popEl.parentElement.getBoundingClientRect();
        if (wrap.width < 560) {
          popEl.classList.add('is-docked');
          if (fresh) popEl.scrollIntoView?.({ block: 'nearest' });
        } else {
          const anchor = parseFloat(popEl.style.left) / 100 * wrap.width;
          const half = popEl.offsetWidth / 2;
          const left = Math.min(Math.max(anchor, half + 8), wrap.width - half - 8);
          popEl.style.left = `${left}px`;
          popEl.style.setProperty('--ax', `${(anchor - left + half).toFixed(0)}px`);
        }
      }
      fresh = false;
      const svgEl = el.querySelector('.gflow-map-svg');
      const lonLatAt = e => {
        const ctm = svgEl?.getScreenCTM();
        if (!ctm) return { lon: 0, lat: 0 };
        const pt = new DOMPoint(e.clientX, e.clientY).matrixTransform(ctm.inverse());
        const { lon0, k, ty } = view.frame();
        return { lon: lon0 + pt.x / GMAP.W * 360 / k, lat: GMAP.lat1 - (ty + pt.y / k) / GMAP.H * (GMAP.lat1 - GMAP.lat0) };
      };
      const open = (area, iso3, e) => { pick = { area, iso3, ...lonLatAt(e) }; fresh = true; };
      el.querySelectorAll('[data-gflow-riskarea]').forEach(node => node.addEventListener('click', e => {
        open(seas.find(a => a.id === node.dataset.gflowRiskarea), null, e);
        view.redraw();
      }));
      // Where a country click also selects its flows, the card shows after that redraw.
      el.querySelectorAll('[data-gflow-riskcountry]').forEach(node => node.addEventListener('click', e => {
        const iso3 = node.dataset.gflowRiskcountry;
        const area = areaOfCountry(iso3);
        if (!area) return;
        open(area, iso3, e);
        if (!view.picksCountry || !node.hasAttribute('data-gflow-country')) view.redraw();
      }, true));
    };
    return { only, rows: () => cargo.rows(), landRisk: () => on() ? countries : null, seaSvg, boxSvg, ringSvg, overlayHtml, controlsHtml, legendHtml, onlyMap, noteFor, panelHtml, bind };
  };

  const renderGlobalFlowsInto = mount => {
    mount.innerHTML = '<p class="shipping-empty">경제권 간 교역 자료를 불러오는 중…</p>';
    Promise.all([loadGlobalMix(), loadGlobalLanes(), loadWorldGeo().catch(() => null), loadIntraAsia().catch(() => null), loadFuelMarket().catch(() => null), loadInsurance().catch(() => null), loadCountryPorts().catch(() => null), window.ShippingBunker?.pricesReady, loadSeaState().catch(() => null), loadSeaWeek().catch(() => null)]).then(([mix, lanes, geo, monitor, fuelMarket, ins, cports, , sea, seaNow]) => {
      useSea(sea, seaNow);
      if (!mount.isConnected) return;
      const countries = asArray(mix.countries);
      const econ = `${countries.length}개 경제권`;
      const pairs = asArray(mix.pairs);
      const names = mix.chapter_names_ko || {};
      const name = iso3 => countries.find(c => c.iso3 === iso3)?.name_ko || iso3;
      const portOf = node => asArray(lanes.ports).find(p => p.node === node);
      const nodeName = node => { const p = portOf(node); return p && p.node !== p.iso3 ? `${name(p.iso3)}·${p.port_ko}` : name(p?.iso3 || node); };
      const byNodes = new Map(asArray(lanes.lanes).map(l => [`${l.a}|${l.b}`, l]));
      const laneOf = (a, b) => byNodes.get(`${a}|${b}`) || byNodes.get(`${b}|${a}`);
      const corridorName = id => asArray(mix.corridors).find(c => c.id === id)?.name_ko || asArray(lanes.corridors).find(c => c.id === id)?.name_ko || id;
      const observed = id => asArray(mix.observed_check?.corridors).find(r => r.id === id);
      // Hormuz-like corridors have no sea detour (ports inside): fewer transits
      // means less trade moving, not cargo going round.
      const noDetour = id => { const c = asArray(mix.closures).find(x => x.id === id); return !!c && !(c.avg_extra_nm > 0); };
      const obsText = (id, v) => v < 0.67 ? `기준의 ${formatPct(v * 100, 0)} · ${noDetour(id) ? '통항 감소' : '우회 중'}` : v > 1.5 ? `기준의 ${formatNumber(v, 1)}배 · 우회 화물 유입` : '평소 수준';
      const transitCallout = ids => {
        const low = asArray(ids).filter(id => (observed(id)?.vs_baseline ?? 1) < 0.67);
        if (!low.length) return '';
        const go = low.filter(id => !noDetour(id)), stuck = low.filter(noDetour);
        const pct = id => `${escapeHtml(corridorName(id))} 최단 항로 기준의 약 ${formatPct(observed(id).vs_baseline * 100, 0)}`;
        return `<div class="shipping-callout"><strong>지금 실제 통항:</strong> ${low.map(pct).join(' · ')}만 지나고 있습니다.${go.length ? ` ${escapeHtml(go.map(corridorName).join('·'))}는 다른 길로 돌아가는 화물이 많습니다.` : ''}${stuck.length ? ` ${escapeHtml(stuck.map(corridorName).join('·'))}는 우회로가 없어 줄어든 만큼 물동량 자체가 줄었습니다.` : ''}</div>`;
      };
      // War-risk insurance: the shared layer, fed with this view's container cargo per sea lane.
      const riskRows = (() => {
        let rows = null;
        return () => rows || (rows = pairs.flatMap(p => asArray(p.legs).map(leg => ({ leg, lane: laneOf(leg.a, leg.b) })).filter(x => x.lane && !x.lane.overland)
          .map(({ leg, lane }) => ({ lane, o: p.origin, d: p.destination, label: `${name(p.origin)}→${name(p.destination)}`, v: annual(p) * leg.share, teu: (p.container_core_teu_est_annualized || 0) * leg.share }))));
      })();
      const risk = warRiskLayer({ ins, corridorName, countryName: iso3 => countries.find(c => c.iso3 === iso3)?.name_ko, cargo: {
        noun: '컨테이너 화물', scope: () => `${econ} · 연간`, rows: riskRows,
        fmt: (rows, short) => {
          const teu = rows.reduce((t, r) => t + r.teu, 0);
          return `${formatUsdShort(rows.reduce((t, r) => t + r.v, 0))}${!short && teu ? ` (적재 약 ${formatTeuShort(teu)})` : ''}`;
        },
        ends: lane => [lane.a, lane.b].map(node => portOf(node)?.iso3),
        missing: iso3 => countries.some(c => c.iso3 === iso3) ? '' : `컨테이너 교역 자료(${econ})에 없는 나라라 수치가 없습니다.`,
        years: area => asArray(area.corridors).filter(id => finite(observed(id)?.vs_baseline)).map(id => `${escapeHtml(corridorName(id))} ${escapeHtml(obsText(id, observed(id).vs_baseline))}`).join(' · '),
        corridorRows: () => asArray(ins?.corridors).map(c => ({
          id: c.id, name: c.name_ko, v: c.cargo_value_usd || 0, amount: formatUsdShort(c.cargo_value_usd),
          observed: finite(c.observed_vs_baseline) ? `<span style="color:${c.observed_vs_baseline < 0.67 || c.observed_vs_baseline > 1.5 ? '#fbbf24' : '#cbd5e1'}">${escapeHtml(obsText(c.id, c.observed_vs_baseline))}</span>` : '',
          detour: finite(c.detour_extra_nm) && c.detour_extra_nm > 0 ? `${escapeHtml(c.detour_via_ko || '우회')} +${formatNumber(c.detour_extra_nm)}nm · +${formatNumber(c.detour_extra_days, 1)}일` : c.detour_via_ko ? `<small style="color:#94a3b8">${escapeHtml(c.detour_via_ko)}</small>` : ''
        })),
        intro: '그 해역을 지나는 컨테이너 화물가액(최단 항로 기준)과, 실제로 그 길을 피하고 있는지(PortWatch 통항), 피하면 얼마나 더 가는지를 나란히 놓았습니다.',
        note: `화물가액은 ${econ} 컨테이너 교역이 최단 항로로 간다고 볼 때의 값입니다.`
      } });
      const annual = p => p.container_core_usd_annualized ?? p.container_core_usd;
      const top = p => asArray(p.top_container_chapters).map(c => chapterRow(c, names));
      const selectable = new Set(countries.map(c => c.iso3));
      const sorted = [...countries].sort((a, b) => a.name_ko.localeCompare(b.name_ko, 'ko'));
      const ALL = 'ALL';
      let origin = ALL;
      let selLane = null;
      let route = null;
      let routeLane = null; // lane clicked inside a major-route view
      let portBox = null;  // open port cluster box (index), country view only
      let lon0 = GMAP.lon0;
      const view = { k: 1, ty: 0 };
      let openGroup = null; // region opened in the country toggle
      let direction = 'both';
      let dest = null;
      const partnerOf = p => dirOf(p, origin) === 'in' ? p.origin : p.destination;
      const keyOf = p => flowKey(p, origin);
      const totals = mix.totals || {};

      const groupOf = iso3 => countries.find(c => c.iso3 === iso3)?.lane_group;
      const groups = asArray(mix.trade_lanes?.groups);
      const groupName = id => groups.find(g => g.id === id)?.name_ko || id;
      const pairOf = (o, d) => pairs.find(p => p.origin === o && p.destination === d);
      // "A가 B보다 2.3배" for two one-way flows; null when either side is missing.
      const lopsided = (x, y) => x > 0 && y > 0 ? (x >= y ? x / y : -(y / x)) : null;
      const bar = (value, max, color) => `<span class="gflow-bar"><i style="width:${max ? Math.max(2, value / max * 100).toFixed(1) : 0}%;background:${color}"></i></span>`;

      const corridorsOf = p => {
        const out = new Map();
        asArray(p.legs).forEach(leg => asArray(laneOf(leg.a, leg.b)?.corridors).forEach(id => out.set(id, (out.get(id) || 0) + leg.share)));
        return out;
      };

      // Segments to draw: {key, lane, from, usd, hs2, active, title}. key is what a
      // click picks: the partner in a country view, the lane in the all-routes view.
      const mapSvg = segments => {
        const max = Math.max(1, ...segments.map(s => s.weight));
        const flows = segments.map(sg => {
          const path = sg.lane.a === sg.from ? sg.lane.path : [...sg.lane.path].reverse();
          const width = 0.8 + 6 * Math.sqrt(sg.weight / max);
          const shift = sideShift(segments, sg, width);
          return GF_COPIES.map(dx => `<path${shift} d="${gflowPath(path, dx, lon0)}" fill="none" stroke="${sg.color || mixColor(sg.hs2)}" stroke-width="${width.toFixed(1)}"${sg.lane.overland ? ' stroke-dasharray="2 4"' : ''}
            stroke-linecap="round" stroke-linejoin="round" opacity="${sg.active ? 0.95 : 0.4}" data-gflow-pick="${escapeHtml(sg.key)}"><title>${escapeHtml(sg.title)}</title></path>`).join('');
        }).join('');
        const boxes = risk.boxSvg(lanes.corridors, lon0);
        const jwcRings = risk.ringSvg(lanes.corridors, lon0);
        // Labels only for the chosen lane's ends (or a route's four largest lanes): Europe crowds otherwise.
        const highlighted = new Set(segments.filter(s => s.label ?? s.active).flatMap(s => [s.lane.a, s.lane.b]));
        const involved = new Set(segments.flatMap(s => [s.lane.a, s.lane.b]));
        const ports = asArray(lanes.ports).map(p => {
          const cy = gfY(p.coordinates[1]);
          const role = p.iso3 === origin ? 'origin' : p.iso3 === dest?.split(':')[1] ? 'dest' : highlighted.has(p.node) && origin === ALL ? 'dest' : '';
          const hub = GFLOW_HUBS[p.node];
          return GF_COPIES.map(dxl => {
            const cx = gfX(gfWrap(p.coordinates[0], lon0) + dxl, lon0);
            const [dx, dy, anchor] = GFLOW_LABEL_NUDGE[p.node] || (cx > GMAP.W - 140 ? [-7, -6, 'end'] : [6, 4, 'start']);
            const label = role ? `<text x="${(cx + dx).toFixed(1)}" y="${(cy + dy).toFixed(1)}" text-anchor="${anchor}" class="mix-port-label is-active">${escapeHtml(nodeName(p.node))}</text>` : '';
            return `<g data-gflow-country="${escapeHtml(p.iso3)}">
              ${hub ? `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="7" fill="none" stroke="#a78bfa" stroke-width="1.2" stroke-dasharray="2 1.5" />` : ''}
              <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${role ? 4.5 : involved.has(p.node) ? 3 : 2}" fill="${role === 'origin' ? '#38bdf8' : role === 'dest' ? '#fbbf24' : '#e2e8f0'}" stroke="#0b1220" stroke-width="1" />
              ${label}<title>${escapeHtml(`${nodeName(p.node)}${hub ? ' · 환적 허브' : ''} — 클릭하면 이 나라의 흐름`)}</title></g>`;
          }).join('');
        }).join('');
        const legend = [['85', '전기·전자'], ['84', '기계·컴퓨터'], ['39', '플라스틱'], ['87', '자동차·부품'], ['', '기타']]
          .map(([hs, label]) => `<span><i style="background:${hs ? mixColor(hs) : MIX_OTHER_COLOR}"></i>${label}</span>`).join('');
        return `${risk.controlsHtml()}<div class="cascade-map-wrap gflow-map-wrap"><svg viewBox="0 0 ${GMAP.W} ${GMAP.H}" class="cascade-map-svg gflow-map-svg" role="img" aria-label="${escapeHtml(origin === ALL ? `${econ} 주요 컨테이너 항로` : `${name(origin)}의 컨테이너 화물 흐름`)}">
            <rect width="${GMAP.W}" height="${GMAP.H}" fill="#0b1220" />
            <g data-gflow-pan>${risk.seaSvg(lon0)}${gflowLand(geo, selectable, origin, lon0, risk.landRisk())}${boxes}${flows}${jwcRings}${ports}${portMarks()}</g>
          </svg>${portBoxHtml()}${risk.overlayHtml(lon0)}</div>
          <div class="mix-legend">${origin === ALL && !route ? `<span>선 색 = 정기항로:</span>${LINER_TRADES.map(t => `<span><i style="background:${t.color}"></i>${escapeHtml(t.label)}</span>`).join('')}` : !route && direction === 'both' ? `<span>선 색 = 방향:</span>${FLOW_DIRS.map(d => `<span><i style="background:${d.color}"></i>${d.name}</span>`).join('')}<span>수출이나 수입만 보면 1위 품목별 색으로 바뀝니다</span>` : `<span>선 색 = 1위 품목:</span>${legend}`}</div>
          <div class="mix-legend"><span>굵기 = ${origin === ALL ? '연간 적재 컨테이너(TEU, 추정)' : '연간 컨테이너 화물액'}</span><span>점선 상자 = 해협·회랑</span><span><i style="background:transparent;border:1px dashed #a78bfa;border-radius:50%"></i>환적 허브</span><span>지도: 스크롤로 확대·축소, 끌어서 이동</span></div>
          ${risk.legendHtml()}`;
      };

      // All routes: every pair's sea legs summed per lane, each direction kept.
      const laneFlows = (() => {
        const out = new Map();
        pairs.forEach(p => asArray(p.legs).forEach(leg => {
          const lane = laneOf(leg.a, leg.b);
          if (!lane || lane.overland || !asArray(lane.path).length) return;
          const key = `${lane.a}|${lane.b}`;
          const row = out.get(key) || { key, lane, usd: 0, ab: 0, ba: 0, teuAb: 0, teuBa: 0, hs: {}, pairs: [] };
          const usd = annual(p) * leg.share;
          const teu = (p.container_core_teu_est_annualized || 0) * leg.share;
          const forward = leg.a === lane.a;
          row.usd += usd;
          row[forward ? 'ab' : 'ba'] += usd;
          row[forward ? 'teuAb' : 'teuBa'] += teu;
          const first = top(p)[0];
          if (first) row.hs[first.hs2] = (row.hs[first.hs2] || 0) + usd;
          row.pairs.push({ p, usd, forward });
          out.set(key, row);
        }));
        return [...out.values()].sort((a, b) => (b.teuAb + b.teuBa) - (a.teuAb + a.teuBa));
      })();
      // The opening map: each liner trade's largest port lanes, by boxes.
      const nodeGroup = new Map(asArray(lanes.ports).map(p => [p.node, groupOf(p.iso3)]));
      const tradeOf = lane => {
        const [x, y] = [nodeGroup.get(lane.a), nodeGroup.get(lane.b)];
        return LINER_TRADES.find(t => (t.a === x && t.b === y) || (t.a === y && t.b === x)) || null;
      };
      const mainLanes = LINER_TRADES.flatMap(t => laneFlows.filter(row => tradeOf(row.lane) === t).slice(0, t.lanes).map((row, i) => ({ row, trade: t, first: i === 0 })))
        .sort((a, b) => (b.row.teuAb + b.row.teuBa) - (a.row.teuAb + a.row.teuBa));
      const dominant = hs => Object.entries(hs).sort((a, b) => b[1] - a[1])[0]?.[0];

      const laneDetail = row => {
        if (!row) return '<p class="shipping-empty">지도의 선이나 표의 행을 고르면 그 항로의 양방향이 나옵니다.</p>';
        const { lane } = row;
        const [a, b] = [nodeName(lane.a), nodeName(lane.b)];
        const r = lopsided(row.teuAb, row.teuBa);
        const list = forward => row.pairs.filter(x => x.forward === forward).sort((x, y) => y.usd - x.usd).slice(0, 4)
          .map(x => `${escapeHtml(name(x.p.origin))}→${escapeHtml(name(x.p.destination))} ${formatUsdShort(x.usd)}`).join('<br>') || '—';
        const crossed = asArray(lane.corridors);
        const diverted = crossed.filter(id => (observed(id)?.vs_baseline ?? 1) < 0.67);
        return `
          <h3 class="mix-pair-title">${escapeHtml(a)} ↔ ${escapeHtml(b)}</h3>
          <div class="shipping-kpi-grid mix-pair-kpis">
            ${kpi(`${a} → ${b}`, formatUsdShort(row.ab), row.teuAb ? `적재 약 ${formatTeuShort(row.teuAb)}` : '')}
            ${kpi(`${b} → ${a}`, formatUsdShort(row.ba), row.teuBa ? `적재 약 ${formatTeuShort(row.teuBa)}` : '')}
            ${kpi('방향 차이 (TEU)', r === null ? '—' : Math.abs(r) < 1.15 ? '비슷' : `${formatNumber(Math.abs(r), 1)}배`, r === null || Math.abs(r) < 1.15 ? '' : `${r > 0 ? a : b} 쪽에서 나가는 화물이 많음`)}
            ${kpi('바닷길', `${formatNumber(lane.distance_nm)}nm`, `통상 편도 ${usualText(linerDays(lane))} (16노트)`)}
          </div>
          <div class="mix-map-grid" style="margin:8px 0"><p class="shipping-note" style="margin:0"><strong>${escapeHtml(a)} → ${escapeHtml(b)}</strong><br>${list(true)}</p><p class="shipping-note" style="margin:0"><strong>${escapeHtml(b)} → ${escapeHtml(a)}</strong><br>${list(false)}</p></div>
          <p class="shipping-note"><strong>지나는 해협·회랑:</strong> ${crossed.length ? crossed.map(id => escapeHtml(corridorName(id))).join(' · ') : '없음 (열린 바다)'}</p>
          ${transitCallout(diverted)}
          ${risk.noteFor([lane])}
          ${fuelBlock(lane)}`;
      };

      const bindPan = mapEl => bindMapView(mapEl, view, { getLon0: () => lon0, setLon0: v => { lon0 = v; portBox = null; }, redraw: () => drawMap() });
      const resetView = () => { view.k = 1; view.ty = 0; };

      const detail = p => {
        if (!p) return '<p class="shipping-empty">흐름이나 표의 행을 고르면 그 국가 쌍이 나옵니다.</p>';
        const crossed = [...corridorsOf(p).entries()].sort((a, b) => b[1] - a[1]);
        const diverted = crossed.filter(([id]) => (observed(id)?.vs_baseline ?? 1) < 0.67);
        const legs = asArray(p.legs).filter(l => !laneOf(l.a, l.b)?.overland);
        const distance = legs.length ? legs.reduce((s, l) => s + (laneOf(l.a, l.b)?.distance_nm || 0) * l.share, 0) / legs.reduce((s, l) => s + l.share, 0) : null;
        const back = pairOf(p.destination, p.origin);
        const ratio = back ? lopsided(annual(p), annual(back)) : null;
        const teuRatio = back ? lopsided(p.container_core_teu_est_annualized, back.container_core_teu_est_annualized) : null;
        return `
          <h3 class="mix-pair-title">${escapeHtml(name(p.origin))} → ${escapeHtml(name(p.destination))}</h3>
          <div class="shipping-kpi-grid mix-pair-kpis">
            ${kpi('컨테이너 화물 (연)', formatUsdShort(annual(p)), `${formatPeriod(p.period_from)}–${formatPeriod(p.period_to)}${p.months_reported < (mix.window_months || 12) ? ` · ${formatNumber(p.months_reported)}개월치 연환산` : ''}`)}
            ${kpi('적재 컨테이너 (연, 추정)', finite(p.container_core_teu_est_annualized) ? formatTeuShort(p.container_core_teu_est_annualized) : '—', p.basis === 'mirror_destination_imports_cif' ? '도착국 수입 신고(미러)' : '출발국 수출 신고')}
            ${kpi('바닷길', distance ? `${formatNumber(distance)}nm` : '육로 위주', distance ? `통상 편도 ${usualText(pairDays(p))} (16노트)` : '인접국·국내 구간')}
            ${kpi(`반대 방향 (${name(p.destination)}→${name(p.origin)})`, back ? formatUsdShort(annual(back)) : '—',
              ratio === null ? `${econ} 자료에 없음` : `${Math.abs(ratio) < 1.15 ? '양방향이 비슷' : `${ratio > 0 ? '이 방향' : '반대 방향'}이 금액 ${formatNumber(Math.abs(ratio), 1)}배`}${teuRatio !== null && Math.abs(teuRatio) >= 1.15 ? ` · TEU ${formatNumber(Math.abs(teuRatio), 1)}배` : ''}`)}
          </div>
          <div>${top(p).map(c => `<span class="shipping-chip" title="HS ${escapeHtml(c.hs2)}"><i class="mix-dot" style="background:${mixColor(c.hs2)}"></i>${escapeHtml(c.name_ko)} ${formatPct((c.share || 0) * 100, 0)}</span>`).join('')}</div>
          <p class="shipping-note"><strong>지나는 해협·회랑:</strong> ${crossed.length ? crossed.map(([id, share]) => `${escapeHtml(corridorName(id))}${share < 0.999 ? ` (${formatPct(share * 100, 0)})` : ''}`).join(' · ') : '없음'}${asArray(p.legs).length > 1 ? ` — ${asArray(p.legs).map(l => `${escapeHtml(nodeName(l.a))}→${escapeHtml(nodeName(l.b))} ${formatPct(l.share * 100, 0)}`).join(', ')}` : ''}</p>
          ${transitCallout(diverted.map(([id]) => id))}
          ${risk.noteFor(asArray(p.legs).map(l => laneOf(l.a, l.b)).filter(l => l && !l.overland))}
          ${['HKG', 'SGP'].includes(p.origin) ? `<p class="shipping-note"><strong>재수출 주의:</strong> ${escapeHtml(name(p.origin))} 수출의 상당 부분은 재수출이라 실제 원산지가 다를 수 있습니다.</p>` : ''}`;
      };

      const hubPanel = () => {
        const hubs = Object.entries(GFLOW_HUBS).map(([node, id]) => ({ node, entry: asArray(monitor?.hub_ports).find(h => h.id === id) })).filter(h => h.entry);
        if (!hubs.length) return '';
        return panel('TRANSSHIPMENT HUBS', '환적 허브 — 지도에 그리지 않은 경유지', `
          <p class="shipping-note" style="margin-top:0">위 흐름은 출발국에서 도착국으로 바로 가는 것으로 그렸습니다. 실제로는 많은 화물이 아래 허브에서 큰 배와 작은 배 사이를 갈아탑니다. 무료 공개 자료로는 허브 처리량 중 환적이 얼마인지 믿을 만하게 나눌 수 없어서(항만 관측 톤과 무역 통계의 비율이 한국 1.3배·일본 1.7배로, 환적이 훨씬 많은 부산 쪽이 오히려 낮게 나옵니다) 비율을 추정하지 않고 관측 기항만 보여 줍니다.</p>
          ${table(['허브', { label: '1년 평균 컨테이너 기항', align: 'right' }, { label: '최근 7일', align: 'right' }, { label: '전년 대비', align: 'right' }],
            hubs.map(({ node, entry }) => {
              const calls = entry.metrics?.container_port_calls || {};
              return `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(entry.name_ko)}<br><small style="color:#64748b">${escapeHtml(name(entry.iso3))}${node === 'MYS_W' ? ' · 말라카 해협 안' : ''}</small></td>
                <td style="text-align:right">${formatNumber(calls.trailing_365d_mean, 1)}회/일</td>
                <td style="text-align:right">${formatNumber(calls.current_7d_mean, 1)}회/일</td>
                <td style="text-align:right" class="${ratioTone(calls.ratio_yoy)}">${ratioPct(calls.ratio_yoy)}</td></tr>`;
            }).join(''))}`,
          badge('관측', 'observed', 'IMF PortWatch AIS 기반'));
      };

      const regionTable = () => {
        if (!groups.length) return '';
        const own = groupOf(origin);
        const rows = groups.map(g => {
          const out = pairs.filter(p => p.origin === origin && groupOf(p.destination) === g.id).reduce((s, p) => s + annual(p), 0);
          const inn = pairs.filter(p => p.destination === origin && groupOf(p.origin) === g.id).reduce((s, p) => s + annual(p), 0);
          return { g, out, inn };
        }).filter(r => r.out || r.inn).sort((a, b) => (b.out + b.inn) - (a.out + a.inn));
        const max = Math.max(1, ...rows.flatMap(r => [r.out, r.inn]));
        return `<h3 class="mix-pair-title" style="margin-top:18px">${escapeHtml(name(origin))} ↔ 지역별 — 나가는 화물과 들어오는 화물</h3>
          ${table(['상대 지역', `${name(origin)} → 지역`, `지역 → ${name(origin)}`, { label: '방향 차이', align: 'right' }],
            rows.map(({ g, out, inn }) => {
              const r = lopsided(out, inn);
              return `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(g.name_ko)}${g.id === own ? ' <small style="color:#64748b">(역내)</small>' : ''}</td>
                <td>${bar(out, max, '#38bdf8')} ${formatUsdShort(out)}</td>
                <td>${bar(inn, max, '#fbbf24')} ${formatUsdShort(inn)}</td>
                <td style="text-align:right">${r === null ? '—' : Math.abs(r) < 1.15 ? '비슷' : `${r > 0 ? '나가는 쪽' : '들어오는 쪽'} ${formatNumber(Math.abs(r), 1)}배`}</td></tr>`;
            }).join(''))}
          <p class="shipping-note">육로 포함 컨테이너 화물(연환산, 벌크 제외)입니다. ${econ} 상대 교역만 들어 있습니다.</p>`;
      };

      const lanePanel = () => {
        const flows = asArray(mix.trade_lanes?.flows);
        if (!flows.length) return '';
        const cell = (a, b) => flows.find(f => f.from === a && f.to === b) || { sea_usd: 0, sea_teu: 0, top_pairs: [] };
        const seen = new Set();
        const rows = [];
        flows.forEach(f => {
          const key = [f.from, f.to].sort().join('|');
          if (f.from === f.to || seen.has(key)) return;
          seen.add(key);
          // Heavier direction first: the headhaul that sets how many ships the lane needs.
          const [x, y] = cell(f.from, f.to).sea_usd >= cell(f.to, f.from).sea_usd ? [f.from, f.to] : [f.to, f.from];
          rows.push({ x, y, go: cell(x, y), back: cell(y, x) });
        });
        rows.sort((a, b) => (b.go.sea_usd + b.back.sea_usd) - (a.go.sea_usd + a.back.sea_usd));
        // All inter-regional lanes: the first ten open, the rest folded (N.America-Latin America and
        // Europe-Africa sat at 11-12 and were simply cut off before).
        const all = rows.filter(r => r.go.sea_usd + r.back.sea_usd > 0);
        const top = all;
        const max = Math.max(1, ...top.flatMap(r => [r.go.sea_usd, r.back.sea_usd]));
        const intra = flows.filter(f => f.from === f.to && f.sea_usd > 0);
        const laneTable = list => table(['항로권 (많이 가는 쪽 → 적게 오는 쪽)', '해상 컨테이너 화물 (연)', { label: '적재 TEU (연, 추정)', align: 'right' }, { label: '방향 차이 (TEU)', align: 'right' }, '주요 국가 쌍'],
          list.map(({ x, y, go, back }) => {
            const r = lopsided(go.sea_teu, back.sea_teu);
            return `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(groupName(x))} → ${escapeHtml(groupName(y))}<br><small style="color:#64748b">${escapeHtml(groupName(y))} → ${escapeHtml(groupName(x))}</small></td>
              <td>${bar(go.sea_usd, max, '#38bdf8')} ${formatUsdShort(go.sea_usd)}<br>${bar(back.sea_usd, max, '#fbbf24')} ${formatUsdShort(back.sea_usd)}</td>
              <td style="text-align:right">${finite(go.sea_teu) ? formatTeuShort(go.sea_teu) : '—'}<br>${finite(back.sea_teu) ? formatTeuShort(back.sea_teu) : '—'}</td>
              <td style="text-align:right;font-weight:600">${r === null ? '—' : Math.abs(r) < 1.15 ? '비슷' : `${formatNumber(Math.abs(r), 1)}배`}</td>
              <td><small>${pairsText(go)}<br>${pairsText(back)}</small></td></tr>`;
          }).join(''));
        const memberText = id => countries.filter(c => c.lane_group === id).map(c => c.name_ko).join('·');
        const pairsText = c => asArray(c.top_pairs).slice(0, 2).map(p => `${escapeHtml(name(p.origin))}→${escapeHtml(name(p.destination))}`).join(', ');
        return panel('OCEAN TRADE LANES', '대양 항로권 — 지역 사이, 방향별', `
          <p class="shipping-note" style="margin-top:0">해협을 지나지 않는 태평양·대서양 횡단도 포함한 지역 간 해상 컨테이너 화물입니다. 같은 항로권도 방향에 따라 물량이 크게 다릅니다. 많이 가는 쪽(위 줄)이 필요한 선박 수를 정하고, 적게 오는 쪽은 그 차이만큼 빈 컨테이너를 싣고 돌아갑니다.</p>
          ${laneTable(all.slice(0, 10))}
          ${all.length > 10 ? `<details class="gflow-more"><summary>나머지 항로권 ${all.length - 10}개 보기</summary>${laneTable(all.slice(10))}</details>` : ''}
          ${intra.length ? `<p class="shipping-note"><strong>지역 안 해상 교역:</strong> ${intra.map(f => `${escapeHtml(groupName(f.from))} ${formatUsdShort(f.sea_usd)}`).join(' · ')}</p>` : ''}
          <p class="shipping-note">컨테이너로 가는 공산품·소비재·식품만입니다(철광석·석탄·원유·곡물 같은 벌크는 빠져 있어 자원 수출국 쪽이 작게 보입니다). 육로 구간(미·멕시코·캐나다, 유럽 인접국, 남미 인접국, 홍콩↔화남)은 뺀 해상분만입니다. 지역마다 들어 있는 나라만 셉니다 — 중남미: ${escapeHtml(memberText('latin_america'))}, 아프리카: ${escapeHtml(memberText('africa'))}.</p>`,
          badge('공식 통계 + 계산', 'estimated', 'Comtrade 국가 쌍 × searoute'));
      };

      const corridorPanel = () => panel('CORRIDORS', '해협·회랑별 — 최단 항로 기준과 지금 실제 통항', `
        ${table(['해협·회랑', { label: '지나는 컨테이너 화물 (연)', align: 'right' }, { label: '해상 교역 대비', align: 'right' }, { label: '적재 TEU (연, 추정)', align: 'right' }, { label: '지금 실제 통항', align: 'right' }],
          asArray(mix.corridors).slice().sort((a, b) => b.container_core_usd - a.container_core_usd).map(c => {
            const o = observed(c.id);
            const v = o?.vs_baseline;
            const off = o && (v < 0.67 || v > 1.5);
            return `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(c.name_ko)}</td>
              <td style="text-align:right;font-weight:600">${formatUsdShort(c.container_core_usd)}</td>
              <td style="text-align:right">${formatPct((c.share_of_intra_asia || 0) * 100, 0)}</td>
              <td style="text-align:right">${finite(c.container_core_teu_est) ? formatTeuShort(c.container_core_teu_est) : '—'}</td>
              <td style="text-align:right">${o ? `<span style="font-weight:600;color:${off ? '#fbbf24' : '#cbd5e1'}">${escapeHtml(obsText(c.id, v))}${off ? '' : ` (${formatNumber(v, 2)})`}</span>` : '<small style="color:#64748b">관측 없음</small>'}</td></tr>`;
          }).join(''))}
        <p class="shipping-note">왼쪽 세 칸은 모든 화물이 최단 바닷길로 간다고 볼 때의 값입니다. 오른쪽은 PortWatch가 관측한 최근 1년 컨테이너 통항을 모델과 비교해, 최단 항로대로 다니는 ${escapeHtml(asArray(mix.observed_check?.baseline_corridors).map(corridorName).join('·'))}의 평소 비율로 나눈 값입니다. 실제 항로는 상황마다 달라지므로 모델을 관측에 맞춰 고치지 않고 나란히 보여 줍니다. 해협을 고른 상세(초크포인트 모니터 → 컨테이너 화물 탭)에는 국가 쌍 흐름과 봉쇄 시 우회가 있습니다.</p>`,
        badge('관측 + 계산', 'estimated', 'Comtrade 국가 쌍 × searoute · PortWatch 해협 통항'));

      // ---- one-ship voyage fuel on a lane: the bunker module's engine and price
      // assumptions, MRV daily burn of a large container ship (top quarter).
      // A short lane sails a feeder, not a mainliner: bottom quarter under BOX_VOYAGE.longNm.
      const mrvBurnOf = nm => {
        const years = Object.keys(fuelMarket?.supply || {}).sort();
        return fuelMarket?.supply?.[years[years.length - 1]]?.fuel_per_sea_day?.['Container ship']?.[nm >= BOX_VOYAGE.longNm ? 'p75' : 'p25'] || null;
      };
      const FUEL_SPEED_KN = 16;
      const fuelBlock = lane => {
        const eng = window.ShippingBunker?.engine;
        const prices = window.ShippingBunker?.PRICE_DEFAULTS;
        const mrvBurn = mrvBurnOf(lane?.distance_nm);
        if (!eng || !prices || !mrvBurn || lane?.overland || !(lane?.distance_nm > 0)) return '';
        // Speed made good on the fixed schedule, so days and fuel match the voyage box.
        const madeGoodKn = lane.distance_nm / (linerDays(lane) * 24);
        const v = eng.voyageFuel({ distanceNm: lane.distance_nm, speedKn: madeGoodKn, burnPerSeaDay: mrvBurn, ecaSharePct: 5, prices: { vlsfo: prices.vlsfo, mgo: prices.mgo } });
        // Detours worth a line: a crossed corridor that is diverted now, else the longest.
        const detours = Object.entries(lane.closure_detours || {})
          .filter(([, d]) => !d.no_alternative && d.extra_nm > 200)
          .map(([id, d]) => ({ id, d, diverted: (observed(id)?.vs_baseline ?? 1) < 0.67, x: eng.detourExtra({ extraNm: d.extra_nm, speedKn: madeGoodKn, burnPerSeaDay: mrvBurn, priceUsd: prices.vlsfo }) }))
          .sort((a, b) => (b.diverted - a.diverted) || (b.d.extra_nm - a.d.extra_nm))
          // Suez and Bab el-Mandeb share the Cape detour: one line for both.
          .reduce((acc, row) => {
            const same = acc.find(x => x.d.extra_nm === row.d.extra_nm);
            if (same) same.ids.push(row.id); else acc.push({ ...row, ids: [row.id] });
            return acc;
          }, []).slice(0, 2);
        return `<div class="shipping-callout gflow-fuel"><strong>배 한 척 편도 연료</strong> <small style="color:#94a3b8">(${lane.distance_nm >= BOX_VOYAGE.longNm ? '대형 컨테이너선 MRV 상위 25%' : '소형 컨테이너선 MRV 하위 25%'} ${formatNumber(mrvBurn, 0)}t/일 · ${FUEL_SPEED_KN}노트 · VLSFO $${formatNumber(prices.vlsfo)}/t${prices.basis === 'brent' ? ` · 브렌트 $${formatNumber(prices.brent.value, 2)} 연동 추정` : ' 가정'})</small><br>
          ${formatNumber(lane.distance_nm)}nm · 운항일수 약 ${formatNumber(v.seaDays, 1)}일 · 연료 ${formatNumber(v.fuelT, 0)}t · <strong>$${formatNumber(v.costUsd / 1e6, 2)}M</strong>
          ${detours.map(({ ids, d, diverted, x }) => `<br>${escapeHtml(ids.map(corridorName).join('·'))} 우회 시${diverted ? ' (지금 실제로 우회 중)' : ''}: +${formatNumber(d.extra_nm)}nm · +${formatNumber(x.days, 1)}일 · 연료 +${formatNumber(x.fuelT, 0)}t · <strong>+$${formatNumber(x.costUsd / 1e6, 2)}M</strong>`).join('')}
          <br><button type="button" class="shipping-link-button" data-gflow-goto="shipping_bunker">벙커 계산기에서 배 크기·속도·가격 바꿔 보기 →</button></div>`;
      };

      // ---- major route toggles. Members are countries or a lane group; the
      // same picks will serve bulk flows once they join this page.
      const members = x => Array.isArray(x) ? x.filter(iso3 => selectable.has(iso3)) : countries.filter(c => c.lane_group === x).map(c => c.iso3);
      const routeOf = id => ROUTE_PICKS.find(r => r.id === id);
      const routeData = r => {
        const [A, B] = [new Set(members(r.a)), new Set(members(r.b))];
        const go = pairs.filter(p => A.has(p.origin) && B.has(p.destination));
        const back = pairs.filter(p => B.has(p.origin) && A.has(p.destination));
        const sum = (rows, f) => rows.reduce((s, p) => s + (f(p) || 0), 0);
        const goods = rows => {
          const acc = {};
          rows.forEach(p => top(p).forEach(c => { acc[c.hs2] = acc[c.hs2] || { ...c, usd: 0 }; acc[c.hs2].usd += (c.usd || 0) * (annual(p) / (p.container_core_usd || annual(p) || 1)); }));
          const total = Object.values(acc).reduce((s, c) => s + c.usd, 0);
          return Object.values(acc).sort((a, b) => b.usd - a.usd).slice(0, 4).map(c => ({ ...c, share: total ? c.usd / total : 0 }));
        };
        const lanesUsed = new Map();
        [...go, ...back].forEach(p => asArray(p.legs).forEach(leg => {
          const lane = laneOf(leg.a, leg.b);
          if (!lane || !asArray(lane.path).length) return;
          const row = lanesUsed.get(`${lane.a}|${lane.b}`) || { key: `${lane.a}|${lane.b}`, lane, usd: 0, teuAb: 0, teuBa: 0, hs: {} };
          row.usd += annual(p) * leg.share;
          row[leg.a === lane.a ? 'teuAb' : 'teuBa'] += (p.container_core_teu_est_annualized || 0) * leg.share;
          const first = top(p)[0];
          if (first) row.hs[first.hs2] = (row.hs[first.hs2] || 0) + annual(p) * leg.share;
          lanesUsed.set(row.key, row);
        }));
        const corridorShare = new Map();
        const seaTotal = [...lanesUsed.values()].filter(l => !l.lane.overland).reduce((s, l) => s + l.usd, 0);
        lanesUsed.forEach(l => asArray(l.lane.corridors).forEach(id => corridorShare.set(id, (corridorShare.get(id) || 0) + l.usd)));
        return {
          go, back, goUsd: sum(go, annual), backUsd: sum(back, annual),
          goTeu: sum(go, p => p.container_core_teu_est_annualized), backTeu: sum(back, p => p.container_core_teu_est_annualized),
          goGoods: goods(go), backGoods: goods(back),
          lanes: [...lanesUsed.values()].sort((a, b) => (b.teuAb + b.teuBa) - (a.teuAb + a.teuBa)),
          corridors: [...corridorShare.entries()].map(([id, usd]) => [id, seaTotal ? usd / seaTotal : 0]).sort((a, b) => b[1] - a[1])
        };
      };
      const chips = list => list.map(c => `<span class="shipping-chip"><i class="mix-dot" style="background:${mixColor(c.hs2)}"></i>${escapeHtml(c.name_ko)} ${formatPct(c.share * 100, 0)}</span>`).join('');
      const routeDetail = r => {
        const d = routeData(r);
        const ratio = lopsided(d.goTeu, d.backTeu);
        const main = d.lanes.find(l => !l.lane.overland)?.lane;
        const diverted = d.corridors.filter(([id]) => (observed(id)?.vs_baseline ?? 1) < 0.67);
        return `
          <h3 class="mix-pair-title">${escapeHtml(r.label)}</h3>
          <div class="shipping-kpi-grid mix-pair-kpis">
            ${kpi(`${r.aName} → ${r.bName}`, formatUsdShort(d.goUsd), d.goTeu ? `적재 약 ${formatTeuShort(d.goTeu)}` : '')}
            ${kpi(`${r.bName} → ${r.aName}`, formatUsdShort(d.backUsd), d.backTeu ? `적재 약 ${formatTeuShort(d.backTeu)}` : '')}
            ${kpi('방향 차이 (TEU)', ratio === null ? '—' : Math.abs(ratio) < 1.15 ? '비슷' : `${formatNumber(Math.abs(ratio), 1)}배`, ratio === null || Math.abs(ratio) < 1.15 ? '' : `${ratio > 0 ? r.aName : r.bName}에서 나가는 화물이 많음 — 반대 방향은 빈 컨테이너가 섞여 돌아감`)}
          </div>
          <p class="shipping-note" style="margin-bottom:4px"><strong>${escapeHtml(r.aName)} → ${escapeHtml(r.bName)}</strong></p><div>${chips(d.goGoods)}</div>
          <p class="shipping-note" style="margin-bottom:4px"><strong>${escapeHtml(r.bName)} → ${escapeHtml(r.aName)}</strong></p><div>${chips(d.backGoods)}</div>
          <p class="shipping-note"><strong>지나는 해협·회랑 (해상 화물 중 비중):</strong> ${d.corridors.length ? d.corridors.map(([id, share]) => `${escapeHtml(corridorName(id))} ${formatPct(share * 100, 0)}`).join(' · ') : '없음 (열린 바다)'}</p>
          ${transitCallout(diverted.map(([id]) => id))}
          ${risk.noteFor(d.lanes.map(l => l.lane).filter(l => !l.overland))}
          ${main ? `<p class="shipping-note" style="margin-bottom:4px">가장 큰 바닷길: ${escapeHtml(nodeName(main.a))} ↔ ${escapeHtml(nodeName(main.b))}</p>${fuelBlock(main)}` : ''}`;
      };
      const routeSide = r => {
        const d = routeData(r);
        const rows = new Map();
        d.go.forEach(p => { const k = `${p.origin}|${p.destination}`; rows.set(k, { a: p.origin, b: p.destination, go: annual(p), back: 0 }); });
        d.back.forEach(p => { const k = `${p.destination}|${p.origin}`; const row = rows.get(k) || { a: p.destination, b: p.origin, go: 0, back: 0 }; row.back = annual(p); rows.set(k, row); });
        const list = [...rows.values()].sort((x, y) => (y.go + y.back) - (x.go + x.back)).slice(0, 12);
        return table(['국가 쌍', { label: `→ (${r.aName}에서)`, align: 'right' }, { label: `← (${r.bName}에서)`, align: 'right' }, { label: '통상 기간', align: 'right' }],
          list.map(x => `<tr data-gflow-pair="${escapeHtml(x.a)}|${escapeHtml(x.b)}" style="cursor:pointer"><td style="font-weight:500;color:#f1f5f9">${escapeHtml(name(x.a))} ↔ ${escapeHtml(name(x.b))}</td>
            <td style="text-align:right;font-weight:600">${formatUsdShort(x.go)}</td><td style="text-align:right">${formatUsdShort(x.back)}</td>${daysCell(pairDays(pairOf(x.a, x.b) || pairOf(x.b, x.a)))}</tr>`).join(''))
          + '<p class="shipping-note">행을 누르면 그 나라 화면에서 해당 국가 쌍이 열립니다.</p>';
      };

      // ---- representative ports of the chosen country, by cargo type (PortWatch).
      const PORT_TYPES = [['container', '컨테이너', '#38bdf8'], ['dry_bulk', '건화물(벌크)', '#fbbf24'], ['tanker', '탱커(원유·가스·석유제품)', '#f472b6']];
      const INDUSTRY_KO = [[/mineral/i, '광물·연료'], [/vegetable/i, '농산물·곡물'], [/animal/i, '축산·수산'], [/foodstuff/i, '식품'], [/chemical/i, '화학'],
        [/plastic|rubber/i, '플라스틱·고무'], [/hide|leather|fur/i, '가죽'], [/wood/i, '목재·종이'], [/textile/i, '섬유'], [/footwear|headgear/i, '신발'],
        [/stone|glass/i, '석재·유리'], [/metal/i, '금속'], [/machinery|electrical/i, '기계·전기'], [/transport/i, '운송장비'], [/misc/i, '기타 제품']];
      const industryKo = s => INDUSTRY_KO.find(([re]) => re.test(s))?.[1] || s;
      const ORDINAL = { '': 1, second: 2, third: 3, fourth: 4, fifth: 5, sixth: 6, seventh: 7, eighth: 8, ninth: 9, tenth: 10 };
      // "Third largest import port & largest export port in the economy" -> 수입 3위 · 수출 1위 항만
      const factKo = fact => {
        const parts = String(fact).replace(/ in the economy\.?$/i, '').split(/\s*&\s*/).map(part => {
          const m = part.trim().match(/^(?:(\w+)\s+)?largest\s+(import|export)\s+port$/i);
          return m && ORDINAL[(m[1] || '').toLowerCase()] ? `${m[2].toLowerCase() === 'import' ? '수입' : '수출'} ${ORDINAL[(m[1] || '').toLowerCase()]}위` : null;
        });
        return parts.every(Boolean) ? `국내 해상 ${parts.join(' · ')} 항만` : fact;
      };
      const HUB_NAMES = /^(Singapore|Tanjung Pelepas|Port Klang|Busan|Kaohsiung|Hong Kong|Colombo|Tangier-Mediterranean|Algeciras|Gioia Tauro|Jebel Ali|Salalah|Piraeus|Balboa|Manzanillo|Colon|Caucedo|Freeport)$/;
      const portsOf = iso3 => asArray(cports?.countries).find(c => c.iso3 === iso3);
      // A country's ports sit within a few pixels of each other at world scale:
      // ports closer than CLUSTER_PX on screen merge into one "항만 N" badge, and
      // a click opens a box listing them. A port far enough away stands alone.
      const CLUSTER_PX = 22;
      const portClusters = () => {
        if (origin === ALL || route) return [];
        const c = portsOf(origin);
        if (!c) return [];
        const tonnes = p => Object.values(p.year || {}).reduce((s, y) => s + (y.import_t || 0) + (y.export_t || 0), 0);
        const clusters = [];
        asArray(c.ports).filter(p => asArray(p.coordinates).length === 2).sort((a, b) => tonnes(b) - tonnes(a)).forEach(p => {
          const x = gfX(gfWrap(p.coordinates[0], lon0), lon0), y = gfY(p.coordinates[1]);
          const near = clusters.find(k => Math.hypot(k.x - x, k.y - y) < CLUSTER_PX);
          if (near) near.ports.push(p); else clusters.push({ x, y, ports: [p] });
        });
        return clusters;
      };
      const typeOf = p => PORT_TYPES.find(([k]) => p.roles?.[0] === k) || PORT_TYPES[0];
      const portMarks = () => portClusters().map((k, i) => GF_COPIES.map(dx => {
        const x = k.x + gfW(dx), y = k.y;
        if (k.ports.length === 1) {
          const p = k.ports[0];
          return `<g class="gflow-port-mark" data-gflow-portbox="${i}"><rect x="${(x - 3.6).toFixed(1)}" y="${(y - 3.6).toFixed(1)}" width="7.2" height="7.2" transform="rotate(45 ${x.toFixed(1)} ${y.toFixed(1)})" fill="${typeOf(p)[2]}" stroke="#0b1220" stroke-width="1" />
            <title>${escapeHtml(`${p.name} — 눌러서 보기`)}</title></g>`;
        }
        return `<g class="gflow-port-mark" data-gflow-portbox="${i}"><rect x="${(x - 19).toFixed(1)}" y="${(y - 8).toFixed(1)}" width="38" height="16" rx="8" fill="#0b1220" stroke="#e2e8f0" stroke-width="1" />
          <text x="${x.toFixed(1)}" y="${(y + 3.5).toFixed(1)}" text-anchor="middle" class="gflow-port-count">항만 ${k.ports.length}</text>
          <title>${escapeHtml(`${k.ports.map(p => p.name).join(', ')} — 눌러서 보기`)}</title></g>`;
      }).join('')).join('');
      const portBoxHtml = () => {
        const k = portBox === null ? null : portClusters()[portBox];
        if (!k) return '';
        const mt = v => !finite(v) ? '—' : v >= 1e8 ? `${formatNumber(v / 1e8, 1)}억t` : v >= 1e4 ? `${formatNumber(v / 1e4, 0)}만t` : v > 0 ? '1만t 미만' : '0';
        // Beside the cluster horizontally, pinned near the top so it stays inside the (clipped) map frame.
        const left = Math.min(Math.max(k.x / GMAP.W * 100 + 2, 2), 58);
        return `<div class="gflow-portbox" style="left:${left.toFixed(1)}%;top:3%">
          <button type="button" class="gflow-portbox-close" data-gflow-portbox-close aria-label="닫기">×</button>
          ${k.ports.map(p => `<div class="gflow-portbox-row"><strong>${escapeHtml(p.name)}</strong>
            ${asArray(p.roles).map(r => { const t = PORT_TYPES.find(([key]) => key === r); const y = p.year?.[r] || {};
              return `<div><i style="color:${t[2]}">◆</i> ${escapeHtml(t[1].split('(')[0])} ${p.rank[r]}위 · 수입 ${mt(y.import_t)} · 수출 ${mt(y.export_t)}</div>`; }).join('')}
          </div>`).join('')}
        </div>`;
      };
      const portsPanel = () => {
        const c = portsOf(origin);
        if (!c) return '';
        const mt = v => !finite(v) ? '—' : v >= 1e8 ? `${formatNumber(v / 1e8, 1)}억t` : v >= 1e4 ? `${formatNumber(v / 1e4, 0)}만t` : v > 0 ? '1만t 미만' : '0';
        const col = ([key, label, color]) => {
          const list = asArray(c.ports).filter(p => asArray(p.roles).includes(key)).sort((a, b) => a.rank[key] - b.rank[key]);
          if (!list.length) return `<div class="gflow-ports-col"><h4 style="color:${color}">${label}</h4><p class="shipping-note">해당 선박 물동량이 거의 없습니다.</p></div>`;
          return `<div class="gflow-ports-col"><h4 style="color:${color}">◆ ${label}</h4>${list.map(p => {
            const y = p.year?.[key] || {};
            const total = (y.import_t || 0) + (y.export_t || 0);
            const hub = key === 'container' && HUB_NAMES.test(p.name);
            return `<div class="gflow-port">
              <strong>${p.rank[key]}. ${escapeHtml(p.name)}</strong>${hub ? ' <span class="shipping-badge neutral">환적 허브</span>' : ''}
              <div><span class="gflow-bar"><i style="width:${total ? (y.import_t / total * 100).toFixed(0) : 0}%;background:#fbbf24"></i></span><small>수입 ${mt(y.import_t)} · 수출 ${mt(y.export_t)}</small></div>
              <small style="color:#94a3b8">국내 ${label.split('(')[0]} 물동량의 ${formatPct((y.share_of_country || 0) * 100, 0)} · 하루 ${formatNumber((y.calls || 0) / 365, 1)}척 입항</small>
              ${asArray(p.industries).length ? `<div>${asArray(p.industries).map(s => `<span class="shipping-chip">${escapeHtml(industryKo(s))}</span>`).join('')}</div>` : ''}
              ${asArray(p.facts).length ? `<small style="color:#cbd5e1">${escapeHtml(asArray(p.facts).map(factKo).join(' / '))}</small>` : ''}
            </div>`;
          }).join('')}</div>`;
        };
        return `<h3 class="mix-pair-title" style="margin-top:18px">${escapeHtml(name(origin))}의 대표 항만 — 화물 종류별</h3>
          <div class="gflow-ports">${PORT_TYPES.map(col).join('')}</div>
          <p class="shipping-note">IMF PortWatch 최근 1년(~${escapeHtml(c.latest_date || '')}) 선박 흘수로 추정한 수입·수출 톤과 입항 척수입니다. 품목 칩은 그 항만 해상 교역의 상위 품목군(PortWatch 항만 등록부, 화물 종류 구분 없음)입니다. 환적 화물은 내렸다 다시 실어 수입과 수출에 모두 잡히므로 '환적 허브' 항만의 톤은 그 나라 교역보다 큽니다. 환적 비중은 공개 자료로 나눌 수 없어 추정하지 않고, 잘 알려진 환적 허브만 표시합니다.${c.status === 'stale_fallback' ? ' 이번 주 수집에 실패해 이전 자료입니다.' : ''}</p>`;
      };

      const countryRows = (view = direction) => pairs.filter(p => inDirection(p, origin, view)).sort((a, b) => annual(b) - annual(a));
      const laneDaysText = lane => lane.overland ? ' · 육로·하천' : ` · 해로 ${formatNumber(lane.distance_nm)}nm · 통상 편도 ${usualText(linerDays(lane))}`;
      // Usual days of a country pair, weighted over its port legs; null when it goes by land.
      const pairDays = p => {
        const legs = asArray(p?.legs).map(l => ({ share: l.share, lane: laneOf(l.a, l.b) })).filter(l => l.lane && !l.lane.overland);
        const w = legs.reduce((s, l) => s + l.share, 0);
        return w ? legs.reduce((s, l) => s + linerDays(l.lane) * l.share, 0) / w : null;
      };
      const daysCell = days => `<td style="text-align:right;white-space:nowrap">${days ? usualText(days) : '<small style="color:#64748b">육로</small>'}</td>`;
      const isDiverted = id => (observed(id)?.vs_baseline ?? 1) < 0.67;
      // rows: [{ from, to, lane, teuGo, teuBack }], the lane to feature first.
      // Port, not country, names: the box is about a sailing between two ports.
      const portTitle = node => { const p = portOf(node); return p ? `${p.port_ko}(${name(p.iso3)})` : nodeName(node); };
      // The main container ports at both ends (PortWatch, last year), beside the one the model sails from.
      const mainBoxPorts = nodes => {
        const text = [...new Set(nodes.map(n => portOf(n)?.iso3).filter(Boolean))].map(iso3 => {
          const list = asArray(portsOf(iso3)?.ports).filter(p => asArray(p.roles).includes('container')).sort((x, y) => x.rank.container - y.rank.container);
          return list.length ? `<strong>${escapeHtml(name(iso3))}</strong> ${list.map(p => `${escapeHtml(p.name)}(하루 ${formatNumber((p.year?.container?.calls || 0) / 365, 1)}척)`).join(' · ')}` : '';
        }).filter(Boolean).join(' / ');
        return text ? `<p class="shipping-note">주요 컨테이너 항만: ${text} <small>— PortWatch 최근 1년 물동량 상위, 괄호는 컨테이너선 입항</small></p>` : '';
      };
      // What keeping the schedule costs on this lane, one row per thing that goes wrong.
      const linerTable = (lane, baseFuelT, port) => {
        const ship = boxShip(lane.distance_nm), sea = seaMargin(lane, ship), plan = linerDays(lane);
        const priceUsd = window.ShippingBunker?.PRICE_DEFAULTS?.vlsfo;
        const cost = d => { const usd = Math.abs(d) * priceUsd; return priceUsd ? `<br><small>${d < 0 ? '−' : '+'}$${usd >= 1e5 ? `${formatNumber(usd / 1e6, 2)}M` : formatNumber(usd, 0)}</small>` : ''; };
        const cells = c => c.ok
          ? `<td style="text-align:right">${formatNumber(c.speedKn, 1)}노트</td><td style="text-align:right;font-weight:600">${pctChange(c.fuel)}</td><td style="text-align:right">${c.fuel < 1 ? '−' : '+'}${formatNumber(Math.abs(c.fuel - 1) * baseFuelT, 0)}t${cost((c.fuel - 1) * baseFuelT)}</td>`
          : `<td style="text-align:right;color:#fbbf24">${Number.isFinite(c.speedKn) ? `${formatNumber(c.speedKn, 1)}노트` : '—'}</td><td colspan="2" style="text-align:right;color:#fbbf24">만회 불가 (최고 ${BOX_VOYAGE.fastKn}노트)</td>`;
        const row = (label, sub, body) => `<tr><td style="font-weight:500;color:#f1f5f9">${label}${sub ? `<br><small style="color:#94a3b8">${sub}</small>` : ''}</td>${body}</tr>`;
        const ships = extra => Math.ceil((2 * plan * (1 + extra / lane.distance_nm) + port) / 7);
        const detours = Object.entries(lane.closure_detours || {}).filter(([, d]) => !d.no_alternative && d.extra_nm > 0).reduce((acc, [id, d]) => {
          const same = acc.find(x => x.nm === d.extra_nm);
          if (same) same.ids.push(id); else acc.push({ nm: d.extra_nm, ids: [id] });
          return acc;
        }, []).sort((x, y) => y.ids.some(isDiverted) - x.ids.some(isDiverted) || y.nm - x.nm).slice(0, 2);
        return `<h4 class="flow-liner-head">일정을 지키려면 연비가 얼마나 떨어지나</h4>
          <div class="flow-liner-table">${table(['상황', { label: '필요 속도', align: 'right' }, { label: '연료 (편도)', align: 'right' }, { label: '한 척 증감', align: 'right' }], [
            ...(sea.hs === null ? [] : [...(isWeek() && sea.usual ? [row('이번 주 출항', '파고 예보와 이달 평년', cells(linerCase(lane, { margin: sea.typical })))] : []), row(`${isWeek() ? seaWeek.month : flowMonth}월 거친 항차`, '그 달에 바다가 나쁜 편일 때', cells(linerCase(lane, { margin: sea.rough })))]),
            row('1일 늦게 출항해 만회', '항만 혼잡 등', cells(linerCase(lane, { lateDays: 1 }))),
            row('2일 늦게 출항해 만회', '', cells(linerCase(lane, { lateDays: 2 }))),
            ...detours.map(d => {
              const c = linerCase(lane, { extraNm: d.nm }), more = ships(d.nm) - ships(0);
              const label = `${escapeHtml(d.ids.map(corridorName).join('·'))} 우회${d.ids.some(isDiverted) ? ' <small style="color:#fbbf24">(지금 통항 감소)</small>' : ''}`;
              // Too far to make up by speed: the line keeps its speed and adds ships instead.
              return c.ok ? row(label, `+${formatNumber(d.nm)}nm`, cells(c))
                : row(label, `+${formatNumber(d.nm)}nm · 가속으론 ${formatNumber(c.speedKn, 1)}노트가 필요해 불가 → 속도를 유지하고 ${more > 0 ? `배 ${formatNumber(more)}척 추가(주 1회)` : '항만 여유로 흡수'}`,
                  `<td style="text-align:right">${BOX_VOYAGE.speedKn}노트</td><td style="text-align:right;font-weight:600">${pctChange(1 + d.nm / lane.distance_nm)}</td><td style="text-align:right">+${formatNumber(d.nm / lane.distance_nm * baseFuelT, 0)}t${cost(d.nm / lane.distance_nm * baseFuelT)}</td>`);
            })].join(''))}</div>`;
      };
      // Ships now going round a crossed strait: the longest such detour on this lane, if any.
      const currentDetour = lane => Object.entries(lane.closure_detours || {}).filter(([id, d]) => !d.no_alternative && d.extra_nm > 200 && isDiverted(id)).sort((x, y) => y[1].extra_nm - x[1].extra_nm)[0]?.[1].extra_nm || 0;
      // Of the 100 largest lanes, the ones whose fuel depends most on the month.
      const swingNote = () => {
        const list = laneFlows.slice(0, 100).map(r => ({ r, s: linerSwing(r.lane) })).filter(x => x.s).sort((x, y) => y.s.swing - x.s.swing).slice(0, 5);
        return list.length ? `<p class="shipping-note"><strong>월별 날씨 영향이 큰 항로 (물량 상위 100개 중):</strong> ${list.map(({ r, s }) => `${escapeHtml(portOf(r.lane.a)?.port_ko || '')}–${escapeHtml(portOf(r.lane.b)?.port_ko || '')} ${formatNumber(s.swing * 100, 1)}%p(${s.hi.month}월 최대)`).join(' · ')}</p>` : '';
      };
      const voyageBox = (rows, hint) => {
        const sea = rows.filter(r => r.lane && !r.lane.overland && r.lane.distance_nm > 0);
        if (!sea.length) return rows.length ? '<p class="shipping-note flow-voyage">육로·하천 위주 구간이라 바다 항차를 계산하지 않았습니다.</p>' : '';
        const B = BOX_VOYAGE;
        const calc = r => {
          const nm = r.lane.distance_nm;
          const port = nm >= B.longNm ? B.portDaysLong : B.portDaysShort;
          const shipTeu = nm >= B.longNm ? B.shipTeuLong : B.shipTeuShort;
          const cycle = 2 * linerDays(r.lane) + port;
          const teu = Math.max(r.teuGo || 0, r.teuBack || 0);
          return { nm, port, shipTeu, cycle, teu, days: linerDays(r.lane), ships: Math.ceil(cycle / 7), voyages: teu / (shipTeu * B.load) };
        };
        const m = calc(sea[0]);
        const burn = mrvBurnOf(m.nm);
        const baseFuelT = burn ? m.days * burn : null;
        const teuOnBoard = m.shipTeu * B.load;
        const around = 1 + currentDetour(sea[0].lane) / m.nm; // days and fuel at the same speed
        return flowVoyageBox({
          title: `${portTitle(sea[0].from)} ↔ ${portTitle(sea[0].to)}`, hint,
          tiles: `${kpi('거리 (편도)', `${formatNumber(m.nm)}nm`, `약 ${formatNumber(m.nm * 1.852, 0)}km`)}
${kpi('운항일수 (편도 · 일정 고정)', usualText(m.days), around > 1 ? `최단 항로 ${B.speedKn}노트 기준 · 지금처럼 해협을 피해 돌면 약 ${dayText(m.days * around)}일` : `평균 ${B.speedKn}노트 · 정기선이라 달마다 같다고 보고, 날씨 차이는 연료로 계산`)}
            ${baseFuelT ? kpi('연료 (편도 · 연평균)', `${formatNumber(baseFuelT, 0)}t`, `${formatNumber(m.shipTeu)}TEU 선박 적재 ${formatPct(B.load * 100, 0)} 기준 1TEU당 약 ${formatNumber(baseFuelT * 1000 / teuOnBoard, 0)}kg${around > 1 ? ` · 돌면 ${formatNumber(baseFuelT * around, 0)}t` : ''}`) : ''}
            ${kpi('왕복 1항차', `약 ${dayText(m.cycle)}일`, `항해 ${dayText(m.days * 2)}일 + 항만 ${m.port}일 · 한 척이 1년에 약 ${formatNumber(365 / m.cycle, 1)}번`)}
            ${kpi('매주 한 번 띄우려면', `${formatNumber(m.ships)}척`, '왕복 기간 ÷ 7일, 올림')}
            ${kpi('물량의 항차 환산 (연)', m.voyages ? `약 ${formatNumber(m.voyages, m.voyages < 10 ? 1 : 0)}항차` : '—', m.voyages ? `많은 쪽 ${formatTeuShort(m.teu)} ÷ ${formatNumber(m.shipTeu)}TEU 선박(적재 ${formatPct(B.load * 100, 0)}) · ${departureText(m.voyages)}` : 'TEU 추정 없음')}`,
          months: baseFuelT ? `${linerMonthStrip(sea[0].lane, baseFuelT)}${linerTable(sea[0].lane, baseFuelT, m.port)}${origin === ALL ? swingNote() : ''}` : '<p class="shipping-note">연료 자료를 불러오지 못해 연비를 계산하지 못했습니다.</p>',
          rows: sea.length > 1 ? table(['구간', { label: '거리', align: 'right' }, { label: '통상 편도', align: 'right' }, { label: '왕복 1항차', align: 'right' }, { label: '주 1회 운항', align: 'right' }],
            sea.map(r => { const c = calc(r); return `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(portTitle(r.from))} ↔ ${escapeHtml(portTitle(r.to))}</td><td style="text-align:right">${formatNumber(c.nm)}nm</td><td style="text-align:right">${usualText(c.days)}</td><td style="text-align:right">약 ${dayText(c.cycle)}일</td><td style="text-align:right">${formatNumber(c.ships)}척</td></tr>`; }).join('')) : '',
          notes: `${mainBoxPorts([sea[0].from, sea[0].to])}${voyageRef(VOYAGE_REFS.box.find(x => x.ends.includes(sea[0].from) && x.ends.includes(sea[0].to)))}${detourDays(sea[0].lane, m.nm / (m.days * 24), corridorName, isDiverted)}
<p class="shipping-note">운항일수 = 거리 ÷ ${B.speedKn}노트 + 연평균 날씨 여유. 정기선은 날짜를 지키므로 날씨·지연을 속도로 만회한다고 보고, 하루 연료는 속도의 세제곱에 비례한다고 계산했습니다. 기준 소비량은 ${m.nm >= B.longNm ? '대형 컨테이너선(MRV 상위 25%)' : '소형 컨테이너선(MRV 하위 25%)'} ${formatNumber(burn, 0)}t/일이고 선박 크기와 짝지은 것은 가정입니다. 실제 선사는 항만 여유 시간을 쓰거나 기항을 건너뛰기도 해, 연료가 이보다 덜 늘 수 있습니다. 두 항만을 바로 오가는 경우의 계산값이며 선사 운항표가 아닙니다. ${seaNote()} 실제 정기선은 여러 항만에 들르고 환적도 있어 문에서 문까지는 더 걸립니다. ${formatNumber(B.longNm)}nm 이상은 항만 ${B.portDaysLong}일·${formatNumber(B.shipTeuLong)}TEU 선박, 그보다 짧으면 항만 ${B.portDaysShort}일·${formatNumber(B.shipTeuShort)}TEU 선박으로 가정했습니다.</p>`
        });
      };
      const shownLane = () => mainLanes.find(m => m.row.key === selLane)?.row || mainLanes[0]?.row;
      const voyageHtml = () => {
        const r = route && routeOf(route);
        if (r?.arctic) return '';
        if (r) {
          const list = routeData(r).lanes;
          const row = list.find(l => l.key === routeLane) || list.find(l => !l.lane.overland);
          return row ? voyageBox([{ from: row.lane.a, to: row.lane.b, lane: row.lane, teuGo: row.teuAb, teuBack: row.teuBa }], row.key === routeLane ? '' : `${r.label}에서 가장 큰 바닷길입니다. 지도에서 다른 선을 누르면 그 항로로 바뀝니다.`) : '';
        }
        if (origin === ALL) {
          const row = shownLane();
          return row ? voyageBox([{ from: row.lane.a, to: row.lane.b, lane: row.lane, teuGo: row.teuAb, teuBack: row.teuBa }], selLane ? '' : '정기항로 가운데 컨테이너가 가장 많은 바닷길입니다. 지도에서 다른 선을 누르면 그 항로로 바뀝니다.') : '';
        }
        const p = countryRows().find(x => keyOf(x) === dest);
        return p ? voyageBox(asArray(p.legs).map(l => ({ from: l.a, to: l.b, lane: laneOf(l.a, l.b), share: l.share, teuGo: (p.container_core_teu_est_annualized || 0) * l.share })).sort((x, y) => y.share - x.share)) : '';
      };

      const segmentsFor = () => {
        const r = route && routeOf(route);
        if (r && !r.arctic) {
          return routeData(r).lanes.slice(0, 30).map((row, i) => ({
            key: row.key, lane: row.lane, from: row.lane.a, weight: row.teuAb + row.teuBa, hs2: dominant(row.hs), active: !routeLane || row.key === routeLane, label: i < 4,
            title: `${nodeName(row.lane.a)} ↔ ${nodeName(row.lane.b)} · ${r.label} 화물 연 ${formatUsdShort(row.usd)} (양방향)${laneDaysText(row.lane)}`
          }));
        }
        if (origin === ALL) {
          return [...mainLanes].reverse().map(({ row, trade, first }) => ({ // big lanes on top
            key: row.key, lane: row.lane, from: row.lane.a, weight: row.teuAb + row.teuBa, color: trade.color, active: !selLane || row.key === selLane, label: selLane ? row.key === selLane : first && trade.lanes > 2,
            title: `${trade.label} · ${nodeName(row.lane.a)} ↔ ${nodeName(row.lane.b)} · 연 ${formatTeuShort(row.teuAb + row.teuBa)} (→ ${formatTeuShort(row.teuAb)} · ← ${formatTeuShort(row.teuBa)}) · ${formatUsdShort(row.usd)}${laneDaysText(row.lane)}`
          }));
        }
        return countryRows().flatMap(p => asArray(p.legs).map(leg => {
          const lane = laneOf(leg.a, leg.b);
          if (!lane || !asArray(lane.path).length) return null;
          return {
            key: keyOf(p), lane, from: leg.a, weight: annual(p) * leg.share, hs2: top(p)[0]?.hs2, active: keyOf(p) === dest,
            ...(direction === 'both' ? { dir: dirOf(p, origin), color: flowDir(dirOf(p, origin)).color } : {}),
            title: `${name(p.origin)} → ${name(p.destination)} · 연 ${formatUsdShort(annual(p))}${leg.share < 1 ? ` · 이 경로 ${formatPct(leg.share * 100, 0)}` : ''} · ${lane.overland ? '육로·하천' : laneDaysText(lane).slice(3)}`
          };
        })).filter(Boolean);
      };
      // A click on the map opens the lane's voyage box right under it.
      const pick = key => {
        if (route) routeLane = key; else if (origin === ALL) selLane = selLane === key ? null : key; else dest = key;
        draw();
        mount.querySelector('.flow-voyage')?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' });
      };
      const chooseCountry = iso3 => { if (iso3 !== ALL && !selectable.has(iso3)) return; origin = iso3; if (iso3 !== ALL) openGroup = groupOf(iso3); dest = null; direction = 'both'; route = null; portBox = null; draw(); };
      const bindMap = el => {
        el.querySelectorAll('[data-gflow-country]').forEach(x => x.addEventListener('click', () => chooseCountry(x.dataset.gflowCountry)));
        el.querySelectorAll('[data-gflow-pick]').forEach(x => x.addEventListener('click', () => pick(x.dataset.gflowPick)));
        el.querySelectorAll('[data-gflow-portbox]').forEach(x => x.addEventListener('click', e => { e.stopPropagation(); portBox = Number(x.dataset.gflowPortbox); drawMap(); }));
        el.querySelector('[data-gflow-portbox-close]')?.addEventListener('click', () => { portBox = null; drawMap(); });
        bindPan(el);
      };
      const drawMap = () => {
        const el = mount.querySelector('[data-gflow-map]');
        if (!el) return;
        gfView = view;
        el.innerHTML = risk.only() ? risk.onlyMap(geo, lon0, lanes.corridors) : mapSvg(segmentsFor());
        gfView = GF_FULL;
        bindMap(el);
        risk.bind(el, {
          frame: () => ({ lon0, k: view.k, ty: view.ty }), picksCountry: true, redraw: drawMap,
          redrawAll: () => { draw(); return mount.querySelector('[data-gflow-insonly]'); },
          save: () => ({ lon0, ...view, portBox }), restore: x => { lon0 = x.lon0; view.k = x.k; view.ty = x.ty; portBox = x.portBox; }
        });
      };

      const draw = () => {
        if (risk.only()) {
          mount.innerHTML = `${panel('WAR RISK ONLY', '전쟁위험 보험만 보기 — 컨테이너', '<div data-gflow-map></div>')}${risk.panelHtml()}`;
          drawMap();
          return;
        }
        let side;
        let detailHtml;
        const r = route && routeOf(route);
        if (r && !r.arctic) {
          detailHtml = routeDetail(r);
          side = routeSide(r);
        } else if (origin === ALL) {
          detailHtml = laneDetail(shownLane());
          const trades = LINER_TRADES.map(t => ({ t, d: routeData(t) })).filter(x => x.d.goTeu + x.d.backTeu > 0)
            .sort((x, y) => (y.d.goTeu + y.d.backTeu) - (x.d.goTeu + x.d.backTeu));
          const intraTeu = asArray(mix.trade_lanes?.flows).filter(x => x.from === x.to).reduce((n, x) => n + (x.sea_teu || 0), 0);
          side = table(['정기항로', { label: '적재 TEU (연, 추정)', align: 'right' }, { label: '→ / ←', align: 'right' }, { label: '금액', align: 'right' }, { label: '대표 바닷길 · 통상 기간', align: 'right' }],
            trades.map(({ t, d }) => { const sea = d.lanes.find(l => !l.lane.overland); return `<tr data-gflow-route="${t.id}" style="cursor:pointer">
              <td style="font-weight:500;color:#f1f5f9"><i class="gflow-swatch" style="background:${t.color}"></i>${escapeHtml(t.label)}</td>
              <td style="text-align:right;font-weight:600">${formatTeuShort(d.goTeu + d.backTeu)}</td>
              <td style="text-align:right"><small>${formatTeuShort(d.goTeu)} / ${formatTeuShort(d.backTeu)}</small></td>
              <td style="text-align:right">${formatUsdShort(d.goUsd + d.backUsd)}</td>
              <td style="text-align:right"><small>${sea ? `${escapeHtml(nodeName(sea.lane.a))}–${escapeHtml(nodeName(sea.lane.b))}<br>${usualText(linerDays(sea.lane))}` : '—'}</small></td></tr>`; }).join(''))
            + `<p class="shipping-note">행을 누르면 그 항로만 봅니다. 지도에는 항로마다 컨테이너가 많은 바닷길 2~6개를 그렸습니다. 같은 지역 안에서만 도는 화물(연 ${formatTeuShort(intraTeu)})은 이 지도에서 뺐습니다. 아시아 안의 화물은 ‘동북아 ↔ 동남아’ 버튼이나 ‘역내 아시아’ 화면에 있습니다.</p>`;
        } else {
          const rows = countryRows();
          if (!rows.some(p => keyOf(p) === dest)) dest = rows[0] ? keyOf(rows[0]) : null;
          const totalOf = { out: 0, in: 0 };
          rows.forEach(p => { totalOf[dirOf(p, origin)] += annual(p); });
          detailHtml = detail(rows.find(p => keyOf(p) === dest));
          const partnerTable = list => table(['상대국', { label: '컨테이너 화물 (연)', align: 'right' }, { label: '비중', align: 'right' }, '1위 품목', { label: '통상 기간', align: 'right' }],
            list.map(p => `<tr data-gflow-pick="${escapeHtml(keyOf(p))}" style="cursor:pointer"${keyOf(p) === dest ? ' class="is-selected"' : ''}>
              <td style="font-weight:500;color:#f1f5f9">${dirChip(dirOf(p, origin))}${escapeHtml(name(partnerOf(p)))}</td>
              <td style="text-align:right;font-weight:600">${formatUsdShort(annual(p))}</td>
              <td style="text-align:right">${totalOf[dirOf(p, origin)] ? formatPct(annual(p) / totalOf[dirOf(p, origin)] * 100, 0) : '—'}</td>
              <td><small>${escapeHtml(top(p)[0]?.name_ko || '—')}</small></td>${daysCell(pairDays(p))}</tr>`).join(''));
          side = partnerTable(rows.slice(0, 15))
            + (rows.length > 15 ? `<details class="gflow-more"${rows.findIndex(p => keyOf(p) === dest) >= 15 ? ' open' : ''}><summary>나머지 ${formatNumber(rows.length - 15)}곳 보기</summary>${partnerTable(rows.slice(15))}</details>` : '');
        }
        mount.innerHTML = `
          <div class="shipping-kpi-grid">
            ${kpi(`${econ} 컨테이너 교역 (연)`, formatUsdShort(totals.container_core_usd), 'UN Comtrade · 연환산')}
            ${kpi('그중 바다로 가는 몫', finite(totals.sea_container_core_usd) && totals.container_core_usd ? formatPct(totals.sea_container_core_usd / totals.container_core_usd * 100, 0) : '—', '인접국 육로(미·멕시코 등) 제외')}
            ${kpi('적재 컨테이너 (연, 추정)', finite(totals.teu_est) ? formatTeuShort(totals.teu_est) : '—', `1TEU당 ${formatNumber(mix.tonnes_per_teu)}t 가정`)}
          </div>
          ${panel('WHERE THE BOXES GO', r ? (r.arctic ? '북극항로 — 아시아–유럽의 대체 항로' : `${r.label} — 양방향`) : origin === ALL ? '주요 정기항로 — 항로나 나라를 누르면 그 흐름' : `${name(origin)}의 컨테이너 화물 — 어디서 어디로 무엇을`, `
            <div class="shipping-observed-type-controls shipping-sim-row gflow-picks" role="group" aria-label="주요 항로"><small class="gflow-pick-label">주요 항로</small>
              <button type="button" data-gflow-route="" aria-pressed="${!r && origin === ALL}">전체</button>
              ${ROUTE_PICKS.map(x => `<button type="button" data-gflow-route="${x.id}" aria-pressed="${route === x.id}">${escapeHtml(x.label)}</button>`).join('')}
            </div>
            ${countryToggle(sorted, groups, c => c.lane_group, origin, openGroup, 'gflow')}
            <div class="shipping-sim-row">
              ${monthSelect()}
            </div>
            ${origin === ALL || r ? '' : dirToggle('gflow-direction', direction, id => formatUsdShort(countryRows(id).reduce((n, p) => n + annual(p), 0)))}
            ${r?.arctic ? `<p class="shipping-note">부산→로테르담을 북극항로·수에즈·희망봉으로 비교하고, 해빙 관측으로 언제 열리는지 봅니다. 컨테이너 교역 통계가 아니라 대체 항로의 조건입니다. 같은 화면이 선대·항로 › 북극항로에도 있습니다.</p>
            <div data-gflow-arctic class="gflow-arctic"></div>` : `<div data-gflow-map></div>
            ${voyageHtml()}
            <div class="mix-map-grid">
              <div class="mix-pair">${detailHtml}</div>
              <div class="gflow-side">${side}</div>
            </div>
            ${origin === ALL || r ? '' : portsPanel()}
            ${origin === ALL || r ? '' : regionTable()}`}
            <p class="shipping-note">${escapeHtml(mix.boundary_ko || '')} 나라마다 대표 항만 하나(중국·미국·말레이시아는 둘)에서 바다 최단 경로로 이었습니다. 실제 선사 노선·기항 순서가 아니라 국가 쌍 교역이 지나는 바닷길이고, 같은 바닷길을 양방향이 함께 씁니다.</p>`,
            badge('공식 통계 + 계산', 'estimated', `UN Comtrade · ${formatDate(mix.generated_at)} 수집`))}
          ${lanePanel()}
          ${corridorPanel()}
          ${risk.panelHtml()}
          ${hubPanel()}`;
        if (r?.arctic) {
          const slot = mount.querySelector('[data-gflow-arctic]');
          if (window.ShippingArctic) window.ShippingArctic.render(slot);
          else slot.innerHTML = '<p class="shipping-empty">북극항로 모듈을 불러오지 못했습니다.</p>';
        } else {
          drawMap();
        }
        mount.querySelectorAll('[data-gflow-group]').forEach(el => el.addEventListener('click', () => { openGroup = openGroup === el.dataset.gflowGroup ? null : el.dataset.gflowGroup; draw(); }));
        mount.querySelectorAll('[data-gflow-country-pick]').forEach(el => el.addEventListener('click', () => { resetView(); chooseCountry(el.dataset.gflowCountryPick === origin ? ALL : el.dataset.gflowCountryPick); }));
        mount.querySelectorAll('[data-gflow-route]').forEach(el => el.addEventListener('click', () => { route = el.dataset.gflowRoute || null; routeLane = null; selLane = null; origin = ALL; resetView(); draw(); }));
        mount.querySelectorAll('[data-gflow-pair]').forEach(el => el.addEventListener('click', () => {
          const [a, b] = el.dataset.gflowPair.split('|');
          route = null; origin = a; direction = 'both'; dest = `out:${b}`; draw();
        }));
        mount.querySelectorAll('[data-gflow-direction]').forEach(el => el.addEventListener('click', () => { direction = nextDirection(direction, el.dataset.gflowDirection); dest = null; draw(); }));
        mount.querySelectorAll('.gflow-side [data-gflow-pick]').forEach(el => el.addEventListener('click', () => pick(el.dataset.gflowPick)));
      };
      // Once per mount (draw() replaces only the contents): jump to another shipping view.
      mount.addEventListener('click', e => {
        const go = e.target.closest?.('[data-gflow-goto]');
        if (go) document.querySelector(`.dropdown a[data-target="${go.dataset.gflowGoto}"]`)?.click();
      });
      bindMonths(mount, () => draw());
      draw();
    }).catch(() => {
      if (!mount.isConnected) return;
      mount.innerHTML = '<p class="shipping-empty">글로벌 컨테이너 화물 자료가 아직 없습니다 (매주 목요일 갱신).</p>';
    });
  };

  // ------------------------------------------------- global bulk flows
  // bulk_trade_mix.yml: iron ore, coal, wheat, corn, soybeans, bauxite, crude (dirty), clean
  // products and LNG between economies in tonnes (Comtrade annual, max of
  // export and mirror per pair), on the sea route between each commodity's
  // representative ports. Read by ship type -> (tankers: dirty/clean) -> size
  // class: each pair carries one representative class, set by a Baltic-index
  // route (C3, C5, TD3C...), else a distance rule, capped by port limits.
  const loadBulkMix = lazyJson('/public/data/bulk_trade_mix_v1.json');
  const loadBulkLanes = lazyJson('/public/data/bulk_lanes_v1.json');
  const loadGasPrices = lazyJson('/public/data/gas_storage_v1.json');
  // LNG carriers burn boil-off cargo: MRV energy (VLSFO-equivalent tonnes) back to LNG tonnes and MMBtu.
  const LNG_FUEL = { vlsfoMjPerT: 41000, lngMjPerT: 48000, mmbtuPerT: 51.7, cargoT: 78300, natBogPerDay: 0.001 };
  const formatMt = t => !finite(t) ? '—' : t >= 1e8 ? `${formatNumber(t / 1e8, 2)}억t` : t >= 1e6 ? `${formatNumber(t / 1e6, t >= 1e7 ? 0 : 1)}백만t` : `${formatNumber(t / 1e3, 0)}천t`;
  const BULK_FAMILIES = { dry_bulk: ['dry'], tanker: ['dirty', 'clean'], gas: ['lng', 'lpg'] };

  const renderBulkFlowsInto = mount => {
    mount.innerHTML = '<p class="shipping-empty">벌크 화물 자료를 불러오는 중…</p>';
    Promise.all([loadBulkMix(), loadBulkLanes(), loadWorldGeo().catch(() => null), loadFuelMarket().catch(() => null), loadGasPrices().catch(() => null), window.ShippingBunker?.pricesReady, loadShadow().catch(() => null), loadSeaState().catch(() => null), loadSeaWeek().catch(() => null), loadKrCoal().catch(() => null), loadBulkMonths().catch(() => null), loadInsurance().catch(() => null)]).then(([mix, lanes, geo, fuelMarket, gasPrices, , shadow, sea, seaNow, krCoal, monthly, ins]) => {
      useSea(sea, seaNow);
      if (!mount.isConnected) return;
      const segs = asArray(mix.segments);
      const segOf = id => segs.find(s => s.id === id);
      const classes = asArray(mix.classes);
      const clsOf = id => classes.find(c => c.id === id);
      const shipTypes = asArray(mix.ship_types);
      const routes = asArray(mix.routes);
      const routeOf = id => routes.find(r => r.id === id);
      const picks = asArray(mix.route_picks);
      const countries = asArray(mix.countries);
      const name = iso3 => countries.find(c => c.iso3 === iso3)?.name_ko || iso3;
      const members = list => new Set(asArray(list).flatMap(x => countries.some(c => c.iso3 === x) ? [x] : countries.filter(c => c.group === x).map(c => c.iso3)));
      const ports = new Map(asArray(lanes.ports).map(p => [p.id, p]));
      const portName = id => { const p = ports.get(id); return p ? `${name(p.iso3)}·${p.port_ko}` : id; };
      const laneByKey = new Map(asArray(lanes.lanes).map(l => [l.key, l]));
      const corridorName = id => asArray(lanes.corridors).find(c => c.id === id)?.name_ko || id;
      // One row per (pair, size class): a pair's tonnage can be split between two
      // sizes by the PortWatch calibration. t is that part's share of the pair.
      const sizeRows = p => asArray(p.mix).length
        ? p.mix.map(m => ({ ...p, ...m, t: p.t * m.share, parent: p })) : [{ ...p, parent: p }];
      // Cargo with port_splits (iron ore, coal) between big countries is split over several ports at each end (p.split). Those
      // port-to-port rows show once the cargo is chosen; until then a pair is one flow on its main lane.
      const rowSets = pairs => ({
        pairs,
        port: pairs.flatMap(sizeRows),
        whole: pairs.flatMap(p => {
          if (!p.split) return sizeRows(p);
          const byClass = new Map();
          sizeRows(p).forEach(r => {
            const x = byClass.get(r.class);
            if (x) ['t', 'share', 'sea_t', 'voyages', 'ships'].forEach(k => { x[k] += r[k]; });
            else byClass.set(r.class, { ...r, from_port: p.from_port, to_port: p.to_port, lane: p.lane, distance_nm: p.distance_nm });
          });
          return [...byClass.values()];
        })
      });
      const annual = rowSets(asArray(mix.pairs));
      // ---- one month instead of the year. A pair keeps its annual ports and ship sizes and takes the
      // month's tonnes; a month nobody filed drops the pair and is named on screen, never filled in.
      const months = asArray(monthly?.months);
      const monthlySegs = new Set(asArray(monthly?.segments));
      // Coal by kind (HS 270111 / 270112 / 270119): the pair keeps its ports and ships and takes the kind's tonnes.
      const coalKinds = monthly?.coal_kinds;
      let kind = 'all';
      const pairKey = p => `${p.segment}|${p.origin}|${p.destination}`;
      const kindOn = () => coalKinds && kind !== 'all' && segsNow().length === 1 && segsNow()[0] === 'coal' ? kind : null;
      const kindAt = id => asArray(coalKinds?.list).findIndex(k => k.id === id);
      const kindName = id => coalKinds?.list?.[kindAt(id)]?.name_ko || id;
      const kindYear = (p, id) => coalKinds?.annual?.[pairKey(p)]?.[kindAt(id)] ?? 0;
      const kindMonth = (p, id, i) => coalKinds?.months?.[pairKey(p)]?.[kindAt(id)]?.[i] ?? null;
      const yearOf = p => kindOn() ? kindYear(p, kindOn()) : p.t;
      const monthOf = (p, i) => kindOn() ? kindMonth(p, kindOn(), i) : monthly?.pairs?.[pairKey(p)]?.[i] ?? null;
      const daysIn = m => new Date(Date.UTC(Number(m.slice(0, 4)), Number(m.slice(5)), 0)).getUTCDate();
      let volMonth = null; // '2026-03', or null for the year
      let sets = annual;   // what is on screen: the year, or the chosen month
      const monthSets = new Map();
      const setsFor = m => {
        if (!m && !kindOn()) return annual;
        const id = `${m}|${kindOn()}`;
        if (!monthSets.has(id)) {
          const i = m ? months.indexOf(m) : null, pace = m ? 365 / daysIn(m) : 1;
          const amount = p => m ? monthOf(p, i) : yearOf(p);
          monthSets.set(id, rowSets(annual.pairs.filter(p => monthlySegs.has(p.segment) && p.mix && amount(p) > 0).map(p => {
            const f = amount(p) / p.t;
            const x = { ...p, t: p.t * f, sea_t: p.sea_t * f, voyages: p.voyages * f, ships: p.ships * f * pace };
            x.mix = p.mix.map(q => ({ ...q, sea_t: q.sea_t * f, voyages: q.voyages * f, ships: q.ships * f * pace }));
            return x;
          })));
        }
        return monthSets.get(id);
      };
      const monthName = m => `${m.slice(0, 4)}년 ${Number(m.slice(5))}월`;
      const monthOn = () => volMonth && segsNow().every(id => monthlySegs.has(id)) ? volMonth : null;
      const unit = () => monthOn() ? monthName(volMonth) : '연';
      const gapText = v => departureText(monthOn() ? v * 365 / daysIn(volMonth) : v);
      const splitSegs = new Set(asArray(mix.port_splits).map(x => x.segment));
      const byPort = () => { const ids = segsNow(); return ids.length === 1 && splitSegs.has(ids[0]); };
      const splitNames = () => [...splitSegs].map(id => segOf(id)?.name_ko || id).join('·');
      let allPairs = annual.whole; // draw() swaps in the port rows when one cargo with port splits is chosen, and the chosen month
      const ALL = 'ALL';
      // Filters, outermost first.
      let type = 'all';    // all | dry_bulk | tanker | gas
      let sub = 'all';     // tankers: all | dirty | clean
      let cls = 'all';     // a size class
      let cargo = 'all';   // dry bulk: a commodity
      let pick = null;     // a regional route pick
      let tc = null;       // a Baltic timecharter route (C14, P6_82, S8...)
      let baltic = null;   // a named (Baltic-index) route
      let origin = ALL;
      let direction = 'both';
      let dest = null;
      let selLane = null;
      let orePair = null;  // port-to-port table: 'coal|AUS|CHN'
      let oreCell = null;  // and the chosen 'loading|discharge' ports
      let lon0 = GMAP.lon0;
      const view = { k: 1, ty: 0 };
      let openGroup = null; // region opened in the country toggle
      let colorBy = null; // map line colour the user picked: dir | cargo | class
      const colorMode = () => origin === ALL ? (colorBy === 'class' ? 'class' : 'cargo') : colorBy || (direction === 'both' ? 'dir' : 'cargo');
      // Korea's coal, port by port (korea_coal_v1.json): the chosen discharge port and loading port.
      let krTo = asArray(krCoal?.discharge)[0]?.id || null;
      let krFrom = null;
      let krLon0 = -60;
      const krView = { k: 1, ty: 0 };
      // LNG fuel price ($/MMBtu): US FOB proxy from Henry Hub (x1.15 + $2.5), editable on screen.
      const hh = asArray(gasPrices?.benchmarks).find(x => x.id === 'henry_hub_spot')?.latest;
      let lngPrice = finite(hh?.value) ? Math.round((hh.value * 1.15 + 2.5) * 100) / 100 : 8;
      let scope = 'featured'; // nothing picked yet: featured (benchmark) lanes | all lanes

      const subsOf = id => shipTypes.find(t => t.id === id)?.subs;
      const familiesNow = () => type === 'all' ? null : subsOf(type) && sub !== 'all' ? [sub] : BULK_FAMILIES[type];
      const classesNow = () => { const f = familiesNow(); return classes.filter(c => !f || f.includes(c.family)); };
      const segsNow = () => {
        if (type === 'all') return segs.map(s => s.id);
        const t = shipTypes.find(x => x.id === type);
        const base = t?.subs ? t.subs.filter(x => sub === 'all' || x.id === sub).flatMap(x => x.segments) : asArray(t?.segments);
        return cargo === 'all' ? base : base.filter(id => id === cargo);
      };
      const pickSets = id => { const r = picks.find(x => x.id === id); return r ? { r, A: members(r.from), B: members(r.to) } : null; };
      const inPick = (p, ps) => (ps.A.has(p.origin) && ps.B.has(p.destination)) || (ps.r.both_ways && ps.B.has(p.origin) && ps.A.has(p.destination));
      const keep = p => {
        const segOk = segsNow().includes(p.segment);
        if (!segOk) return false;
        if (cls !== 'all' && p.class !== cls) return false;
        if (baltic && p.route !== baltic) return false;
        if (tc && p.tc !== tc) return false;
        const ps = pick && pickSets(pick);
        return !ps || inPick(p, ps);
      };
      const drawn = () => allPairs.filter(p => p.lane && laneByKey.get(p.lane) && keep(p));
      // 같은 필터를 다른 값으로 바꿨을 때의 물동량 — 버튼을 흐리게 하고, 결과가 0일 때 풀어 볼 필터를 찾는 데 쓴다.
      const stateNow = () => ({ type, sub, cls, cargo, pick, baltic, tc, origin, direction });
      // (Always the year: a quiet month must not hide an option.)
      const tonnesWith = over => {
        const st = { ...stateNow(), ...over };
        const t = shipTypes.find(x => x.id === st.type);
        const base = st.type === 'all' ? segs.map(x => x.id)
          : t?.subs ? t.subs.filter(x => st.sub === 'all' || x.id === st.sub).flatMap(x => x.segments) : asArray(t?.segments);
        const segIds = new Set(st.cargo === 'all' || st.type === 'all' ? base : base.filter(id => id === st.cargo));
        const ps = st.pick && pickSets(st.pick);
        let total = 0;
        (byPort() ? annual.port : annual.whole).forEach(p => {
          if (!segIds.has(p.segment) || (st.cls !== 'all' && p.class !== st.cls) || (st.baltic && p.route !== st.baltic) || (st.tc && p.tc !== st.tc)) return;
          if (st.origin !== ALL) { if (!inDirection(p, st.origin, st.direction)) return; }
          else if (!(p.lane && laneByKey.get(p.lane)) || (ps && !inPick(p, ps))) return;
          total += st.origin !== ALL ? p.t : (p.sea_t || 0);
        });
        return total;
      };
      // 결과가 0일 때: 필터를 하나씩 풀어 보고, 흐름이 생기는 것만 바로가기로.
      const emptyHelp = () => {
        if (tonnesWith({}) > 0) return '';
        const tries = [
          cls !== 'all' && [{ cls: 'all' }, `크기 전체로`],
          cargo !== 'all' && [{ cargo: 'all', cls: 'all' }, `화물 전체로`],
          sub !== 'all' && [{ sub: 'all', cls: 'all' }, `${type === 'gas' ? '가스선' : '탱커'} 전체로`],
          type !== 'all' && [{ type: 'all', sub: 'all', cargo: 'all', cls: 'all' }, '선종 전체로'],
          pick && [{ pick: null }, '주요 항로 해제'],
          (baltic || tc) && [{ baltic: null, tc: null }, '운임지수 항로 해제'],
          origin !== ALL && direction !== 'both' && [{ direction: 'both' }, '수출·수입 함께'],
          origin !== ALL && [{ origin: ALL }, '나라 해제']
        ].filter(Boolean).map(([over, label]) => ({ over, label, t: tonnesWith(over) })).filter(x => x.t > 0);
        const why = origin !== ALL
          ? `${escapeHtml(name(origin))}의 ${direction === 'both' ? '수출·수입' : flowDir(direction).short} 중 '${escapeHtml(filterLabel())}'에 해당하는 흐름이 없습니다.`
          : `'${escapeHtml([pick && picks.find(x => x.id === pick)?.label, filterLabel()].filter(Boolean).join(' · '))}'에 해당하는 바닷길 흐름이 없습니다.`;
        return `<div class="shipping-callout bflow-empty"><strong>${why}</strong>
          ${cls !== 'all' && tonnesWith({ cls: 'all' }) > 0 ? ` 이 화물·항로는 ${escapeHtml(clsOf(cls)?.class_ko || '')}로 실어 나르지 않습니다.` : ''}
          ${tries.length ? `<div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:6px">${tries.map((x, i) => `<button type="button" class="shipping-chip" data-bflow-relax="${i}">${escapeHtml(x.label)} · ${formatMt(x.t)}</button>`).join('')}</div>` : ''}</div>`
          + `<script type="application/json" data-bflow-relax-data>${JSON.stringify(tries.map(x => x.over)).replace(/</g, '\\u003c')}</script>`;
      };
      // Before any toggle is picked the map opens on the benchmark lanes (Baltic-index
      // routes and the named major flows); any pick shows every lane that matches it.
      const nothingPicked = () => origin === ALL && !pick && !baltic && !tc && type === 'all' && cls === 'all' && cargo === 'all';
      const featuredOn = () => scope === 'featured' && nothingPicked();
      // Featured: each benchmark route's biggest sea lane, and the pairs on it.
      let featuredCache = null;
      const featuredLanes = () => featuredCache || (featuredCache = (() => {
        const best = {};
        annual.whole.forEach(p => { if (!p.route || !p.lane) return; const b = best[p.route] || (best[p.route] = {}); b[p.lane] = (b[p.lane] || 0) + p.sea_t; });
        return new Set(Object.values(best).map(b => Object.entries(b).sort((x, y) => y[1] - x[1])[0][0]));
      })());
      const viewRows = () => featuredOn() ? drawn().filter(p => p.route && featuredLanes().has(p.lane)) : drawn();
      const tcBaskets = asArray(mix.tc_baskets);
      const tcRoutes = asArray(mix.tc_routes);
      const selectable = new Set(annual.whole.flatMap(p => [p.origin, p.destination]));
      const sortedCountries = countries.filter(c => selectable.has(c.iso3)).sort((a, b) => a.name_ko.localeCompare(b.name_ko, 'ko'));
      const top1 = obj => Object.entries(obj).sort((a, b) => b[1] - a[1])[0]?.[0];
      const sumBy = (rows, key, f) => rows.reduce((acc, p) => { const k = key(p); acc[k] = (acc[k] || 0) + f(p); return acc; }, {});
      const filterLabel = () => {
        const parts = [];
        if (type !== 'all') parts.push(shipTypes.find(x => x.id === type)?.name_ko);
        if (subsOf(type) && sub !== 'all') parts.push(subsOf(type).find(x => x.id === sub)?.name_ko);
        if (cls !== 'all') parts.push(clsOf(cls)?.class_ko);
        if (cargo !== 'all') parts.push(kindOn() ? kindName(kind) : segOf(cargo)?.name_ko);
        if (baltic) parts.push(`${routeOf(baltic)?.code ? `${routeOf(baltic).code} ` : ''}${routeOf(baltic)?.name_ko}`);
        if (tc) parts.push(`${tc} ${tcRoutes.find(r => r.id === tc)?.def_ko || ''}`);
        return parts.filter(Boolean).join(' · ') || '전체 벌크';
      };
      const observed = (id, family) => {
        const metric = family === 'dry' ? 'dry_bulk' : family === 'dirty' || family === 'clean' ? 'tanker' : null;
        return metric ? asArray(mix.observed_check?.metrics?.[metric]?.corridors).find(r => r.id === id) : null;
      };

      // ---- straits under the current ship type and size: what is held up or goes round when one closes.
      const corridorCells = () => {
        const segOk = new Set(segsNow());
        return asArray(mix.corridors).map(c => {
          const cells = asArray(c.cells).filter(x => segOk.has(x.segment) && (cls === 'all' || x.class === cls) && (!familiesNow() || familiesNow().includes(clsOf(x.class)?.family)));
          const sum = k => cells.reduce((s, x) => s + (x[k] || 0), 0);
          return { c, cells, t: sum('sea_t'), stranded: sum('stranded_t'), ships: sum('extra_ships'), nm: sum('detour_t') ? sum('detour_nm_t') / sum('detour_t') : 0,
            byCls: sumBy(cells, x => x.class, x => x.sea_t) };
        });
      };
      const obsParts = id => ['dry_bulk', 'tanker'].map(m => {
        const v = asArray(mix.observed_check?.metrics?.[m]?.corridors).find(x => x.id === id)?.vs_baseline;
        if (!finite(v)) return '';
        return `<span style="color:${v < 0.67 || v > 1.5 ? '#fbbf24' : '#cbd5e1'}">${m === 'dry_bulk' ? '벌크선' : '탱커'} ${v < 0.67 ? `기준의 ${formatPct(v * 100, 0)}` : v > 1.5 ? `기준의 ${formatNumber(v, 1)}배` : `평소 (${formatNumber(v, 2)})`}</span>`;
      }).filter(Boolean);
      // War-risk insurance: the shared layer, fed with the tonnes of the chosen cargo filter (all
      // countries, whichever one the map is showing).
      const risk = warRiskLayer({ ins, corridorName, countryName: iso3 => countries.find(c => c.iso3 === iso3)?.name_ko, cargo: {
        noun: '벌크 화물',
        scope: () => `${[pick && picks.find(x => x.id === pick)?.label, filterLabel()].filter(Boolean).join(' · ')} · ${monthOn() ? unit() : '연간'}`,
        rows: () => drawn().filter(p => p.sea_t > 0).map(p => ({ lane: laneByKey.get(p.lane), o: p.origin, d: p.destination, seg: p.segment, label: `${name(p.origin)}→${name(p.destination)} ${segOf(p.segment)?.name_ko || ''}`, v: p.sea_t })),
        fmt: (rows, short) => {
          const bySeg = Object.entries(sumBy(rows, r => r.seg, r => r.v)).sort((a, b) => b[1] - a[1]);
          return `${formatMt(rows.reduce((t, r) => t + r.v, 0))}${short || bySeg.length < 2 ? '' : ` (${bySeg.slice(0, 3).map(([id, t]) => `${segOf(id)?.name_ko || id} ${formatMt(t)}`).join(', ')}${bySeg.length > 3 ? ' 등' : ''})`}`;
        },
        ends: lane => [lane.a, lane.b].map(id => ports.get(id)?.iso3),
        missing: iso3 => { const c = countries.find(x => x.iso3 === iso3); return c ? c.note_ko || '' : '벌크 교역 자료에 없는 나라라 수치가 없습니다.'; },
        years: area => asArray(area.corridors).map(id => ({ id, parts: obsParts(id) })).filter(x => x.parts.length).map(x => `${escapeHtml(corridorName(x.id))} ${x.parts.join(', ')}`).join(' · '),
        corridorRows: () => {
          const rows = risk.rows();
          return corridorCells().map(({ c, t, stranded, nm }) => {
            const v = rows.reduce((s, r) => s + (asArray(r.lane.corridors).includes(c.id) ? r.v : 0), 0);
            return { id: c.id, name: c.name_ko, v, amount: v ? formatMt(v) : '—', observed: obsParts(c.id).join('<br>'),
              detour: !t ? '' : stranded > t * 0.5 ? '<strong style="color:#f87171">우회로 없음</strong>' : `${escapeHtml(c.via_ko || '우회')}${nm ? ` +${formatNumber(nm)}nm` : ''}` };
          });
        },
        intro: '그 해역을 지나는 벌크 물동량(톤, 최단 항로 기준)과, 실제로 벌크선·탱커가 그 길을 피하고 있는지(PortWatch 통항), 피하면 얼마나 더 가는지를 나란히 놓았습니다. 화물·선종을 고르면 그 화물만 셉니다.',
        note: '물동량은 UN Comtrade 순중량(톤)이 최단 항로로 간다고 볼 때의 값이고 화물가액이 아닙니다. 지도에서 고른 나라로는 좁히지 않습니다.'
      } });

      // ---- lanes: pairs summed per sea lane, each direction kept.
      const laneRows = rows => {
        const out = new Map();
        rows.forEach(p => {
          const lane = laneByKey.get(p.lane);
          const row = out.get(lane.key) || { key: lane.key, lane, t: 0, ab: 0, ba: 0, cls: {}, seg: {}, voyages: 0, ships: 0, pairs: [] };
          const forward = p.from_port === lane.a;
          row.t += p.sea_t;
          row[forward ? 'ab' : 'ba'] += p.sea_t;
          row.cls[p.class] = (row.cls[p.class] || 0) + p.sea_t;
          row.seg[p.segment] = (row.seg[p.segment] || 0) + p.sea_t;
          row.voyages += p.voyages || 0;
          row.ships += p.ships || 0;
          row.pairs.push({ p, forward });
          out.set(lane.key, row);
        });
        return [...out.values()].sort((a, b) => b.t - a.t);
      };
      const countryRows = (view = direction) => allPairs.filter(p => keep(p) && inDirection(p, origin, view));
      const byPartner = () => {
        const out = new Map();
        countryRows().forEach(p => {
          const k = flowKey(p, origin);
          const row = out.get(k) || { key: k, dir: dirOf(p, origin), iso3: k.split(':')[1], t: 0, sea_t: 0, cls: {}, pairs: [] };
          row.t += p.t;
          row.sea_t += p.sea_t || 0;
          if (p.class) row.cls[p.class] = (row.cls[p.class] || 0) + (p.sea_t || 0);
          row.pairs.push(p);
          out.set(k, row);
        });
        return [...out.values()].sort((a, b) => b.t - a.t);
      };

      // ---- map: each sea lane drawn on its searoute path, arrow = laden direction,
      // labels on the biggest lanes = main cargo · ship size · tonnes.
      const CARGO_SHORT = { iron_ore: '철광석', coal: '석탄', wheat: '밀', corn: '옥수수', soybean: '대두', bauxite: '보크사이트', crude: '원유', products: '석유제품', lng: 'LNG', lpg: 'LPG' };
      const CLASS_SHORT = { vloc: '발레막스', capesize: '케이프', panamax: '파나막스', supramax: '수프라', handysize: '핸디', vlcc: 'VLCC', suezmax: '수에즈막스', aframax: '아프라', lr2: 'LR2', lr1: 'LR1', mr: 'MR', lng: 'LNG선', vlgc: 'VLGC', mgc: 'MGC' };
      const colorOf = sg => colorMode() === 'dir' ? flowDir(sg.dir)?.color : colorMode() === 'class' ? clsOf(sg.cls)?.color : segOf(sg.seg)?.color;
      // Projected points of a lane copy, and the point/heading a fraction along it.
      const projected = (path, dx) => {
        const shift = gfWrap(path[0][0], lon0) - path[0][0] + dx;
        return path.map(([lo, la]) => [gfX(lo + shift, lon0), gfY(la)]);
      };
      const along = (pts, frac) => {
        const seg = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]));
        let goal = seg.reduce((s, v) => s + v, 0) * frac;
        for (let i = 0; i < seg.length; i++) {
          if (goal <= seg[i] || i === seg.length - 1) {
            const k = seg[i] ? Math.min(1, goal / seg[i]) : 0;
            const [x0, y0] = pts[i]; const [x1, y1] = pts[i + 1];
            return { x: x0 + (x1 - x0) * k, y: y0 + (y1 - y0) * k, ang: Math.atan2(y1 - y0, x1 - x0) };
          }
          goal -= seg[i];
        }
        return { x: pts[0][0], y: pts[0][1], ang: 0 };
      };
      const mapSvg = segments => {
        const max = Math.max(1, ...segments.map(s => s.t));
        const ordered = [...segments].sort((a, b) => a.t - b.t); // big lanes on top
        const flows = ordered.map(sg => {
          const path = sg.lane.a === sg.from ? sg.lane.path : [...sg.lane.path].reverse();
          const width = 0.8 + 6 * Math.sqrt(sg.t / max);
          const color = colorOf(sg) || '#94a3b8';
          const shift = sideShift(segments, sg, width);
          return GF_COPIES.map(dx => {
            const pts = projected(path, dx);
            if (pts.every(([x]) => x < 0) || pts.every(([x]) => x > GMAP.W)) return '';
            const head = along(pts, 0.62);
            const s = 3 + width * 0.7;
            const arrow = pts.length > 1 && sg.t / max > 0.04
              ? `<path d="M${(head.x + Math.cos(head.ang) * s).toFixed(1)},${(head.y + Math.sin(head.ang) * s).toFixed(1)} L${(head.x + Math.cos(head.ang + 2.5) * s).toFixed(1)},${(head.y + Math.sin(head.ang + 2.5) * s).toFixed(1)} L${(head.x + Math.cos(head.ang - 2.5) * s).toFixed(1)},${(head.y + Math.sin(head.ang - 2.5) * s).toFixed(1)}Z" fill="${color}" stroke="#0b1220" stroke-width="0.6" pointer-events="none" />` : '';
            return `<g${shift}><path d="${gflowPath(path, dx, lon0)}" fill="none" stroke="${color}" stroke-width="${width.toFixed(1)}"
              stroke-linecap="round" stroke-linejoin="round" opacity="${sg.active ? 0.95 : 0.55}" data-bflow-pick="${escapeHtml(sg.key)}"><title>${escapeHtml(sg.title)}</title></path>${arrow}</g>`;
          }).join('');
        }).join('');
        // Labels: biggest lanes first, skip any that would overlap one already placed.
        const placed = [];
        const labelCount = origin === ALL && !pick && !baltic ? 18 : 12;
        const seenPair = new Set(); // port by port: one label per country pair, or Australia-China takes them all
        const labels = [...segments].sort((a, b) => (b.active - a.active) || (b.t - a.t))
          .filter(sg => { if (!byPort()) return true; const k = [sg.lane.a, sg.lane.b].map(id => ports.get(id)?.iso3).join('|'); return !seenPair.has(k) && !!seenPair.add(k); })
          .slice(0, labelCount).map(sg => {
          const path = sg.lane.a === sg.from ? sg.lane.path : [...sg.lane.path].reverse();
          const text = `${sg.dir && direction === 'both' ? `${flowDir(sg.dir).short} ` : ''}${CARGO_SHORT[sg.seg] || ''}${sg.seg2 ? `+${CARGO_SHORT[sg.seg2] || ''}` : ''} · ${CLASS_SHORT[sg.cls] || ''} ${formatMt(sg.t)} · ${usualText(sailDays(sg.lane, sg.cls, sg.from)).slice(2)}`;
          const w = text.length * 6.2 + 12;
          const h = 15;
          for (const frac of [0.45, 0.35, 0.55, 0.25, 0.7]) {
            for (const dx of GF_COPIES) {
              const pt = along(projected(path, dx), frac);
              const box = { x: pt.x - w / 2, y: pt.y - h - 4, w, h };
              if (box.x < 2 || box.x + w > GMAP.W - 2 || box.y < 2 || box.y + h > GMAP.H - 2) continue;
              if (placed.some(o => box.x < o.x + o.w + 3 && box.x + w + 3 > o.x && box.y < o.y + o.h + 2 && box.y + h + 2 > o.y)) continue;
              placed.push(box);
              const color = colorOf(sg) || '#94a3b8';
              return `<g class="bflow-label" data-bflow-pick="${escapeHtml(sg.key)}" style="cursor:pointer">
                <line x1="${pt.x.toFixed(1)}" y1="${pt.y.toFixed(1)}" x2="${pt.x.toFixed(1)}" y2="${(box.y + h).toFixed(1)}" stroke="${color}" stroke-width="0.8" />
                <rect x="${box.x.toFixed(1)}" y="${box.y.toFixed(1)}" width="${w.toFixed(1)}" height="${h}" rx="4" fill="#0b1220" fill-opacity="0.88" stroke="${color}" stroke-width="${sg.active ? 1.6 : 0.9}" />
                <text x="${pt.x.toFixed(1)}" y="${(box.y + 10.8).toFixed(1)}" text-anchor="middle" font-size="10" font-weight="600" fill="#f1f5f9">${escapeHtml(text)}</text>
                <title>${escapeHtml(sg.title)}</title></g>`;
            }
          }
          return '';
        }).join('');
        const boxes = risk.boxSvg(lanes.corridors, lon0);
        // 그림자 선대 항로(러시아 원유 등)를 보거나 러시아·말레이시아 원유를 볼 때 보도된 환적 해역을 ◇로.
        const showSts = (baltic && routeOf(baltic)?.sts) || (['RUS', 'MYS'].includes(origin) && ['all', 'tanker'].includes(type));
        const sts = !showSts ? '' : asArray(mix.sts_hubs).map(h => GF_COPIES.map(dxl => {
          const cx = gfX(gfWrap(h.coordinates[0], lon0) + dxl, lon0);
          const cy = gfY(h.coordinates[1]);
          if (cx < -10 || cx > GMAP.W + 10) return '';
          return `<g class="bflow-sts"><path d="M${cx.toFixed(1)},${(cy - 6).toFixed(1)} L${(cx + 6).toFixed(1)},${cy.toFixed(1)} L${cx.toFixed(1)},${(cy + 6).toFixed(1)} L${(cx - 6).toFixed(1)},${cy.toFixed(1)}Z" fill="#0b1220" stroke="#c084fc" stroke-width="1.6" />
            <text x="${(cx + 8).toFixed(1)}" y="${(cy + 3).toFixed(1)}" font-size="9.5" fill="#d8b4fe">${escapeHtml(h.name_ko)}</text><title>${escapeHtml(`${h.name_ko} — ${h.note_ko}`)}</title></g>`;
        }).join('')).join('');
        const used = new Set(segments.flatMap(s => [s.lane.a, s.lane.b]));
        const lit = new Set(segments.filter(s => s.active).flatMap(s => [s.lane.a, s.lane.b]));
        const marks = [...used].map(id => ports.get(id)).filter(Boolean).map(p => {
          const cy = gfY(p.coordinates[1]);
          const role = p.iso3 === origin ? 'origin' : p.iso3 === dest?.split(':')[1] || lit.has(p.id) ? 'dest' : '';
          return GF_COPIES.map(dxl => {
            const cx = gfX(gfWrap(p.coordinates[0], lon0) + dxl, lon0);
            if (cx < -10 || cx > GMAP.W + 10) return ''; // an off-frame copy: its label would poke in
            const [dx, dy, anchor] = cx > GMAP.W - 140 ? [-7, -6, 'end'] : [6, 4, 'start'];
            return `<g data-bflow-country="${escapeHtml(p.iso3)}">
              <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${role ? 4.5 : 2.6}" fill="${role === 'origin' ? '#38bdf8' : role === 'dest' ? '#fbbf24' : '#e2e8f0'}" stroke="#0b1220" stroke-width="1" />
              ${role ? `<text x="${(cx + dx).toFixed(1)}" y="${(cy + dy).toFixed(1)}" text-anchor="${anchor}" class="mix-port-label is-active">${escapeHtml(portName(p.id))}</text>` : ''}
              <title>${escapeHtml(`${portName(p.id)} — 클릭하면 이 나라의 흐름`)}</title></g>`;
          }).join('');
        }).join('');
        const legend = colorMode() === 'dir' ? FLOW_DIRS.map(d => `<span><i style="background:${d.color}"></i>${d.name}</span>`).join('')
          : colorMode() === 'class'
          ? classesNow().filter(c => segments.some(s => s.cls === c.id)).map(c => `<span><i style="background:${c.color}"></i>${escapeHtml(c.class_ko)}</span>`).join('')
          : segs.filter(x => segments.some(s => s.seg === x.id)).map(x => `<span><i style="background:${x.color}"></i>${escapeHtml(x.name_ko)}</span>`).join('');
        return `<div class="shipping-observed-type-controls shipping-sim-row" role="group" aria-label="선 색 기준" style="margin-bottom:6px">
            <small style="color:#94a3b8;min-width:52px">선 색</small>
            ${origin === ALL ? '' : `<button type="button" data-bflow-color="dir" aria-pressed="${colorMode() === 'dir'}">수출·수입별</button>`}
            <button type="button" data-bflow-color="cargo" aria-pressed="${colorMode() === 'cargo'}">화물별</button>
            <button type="button" data-bflow-color="class" aria-pressed="${colorMode() === 'class'}">선형(크기)별</button>
          </div>
          ${risk.controlsHtml()}<div class="cascade-map-wrap gflow-map-wrap"><svg viewBox="0 0 ${GMAP.W} ${GMAP.H}" class="cascade-map-svg gflow-map-svg" role="img" aria-label="${escapeHtml(`${origin === ALL ? '주요 벌크 항로' : `${name(origin)}의 벌크 흐름`} — ${filterLabel()}`)}">
            <rect width="${GMAP.W}" height="${GMAP.H}" fill="#0b1220" />
            <g data-gflow-pan>${risk.seaSvg(lon0)}${gflowLand(geo, selectable, origin, lon0, risk.landRisk())}${boxes}${flows}${risk.ringSvg(lanes.corridors, lon0)}${marks}${sts}${labels}</g>
          </svg>${risk.overlayHtml(lon0)}</div>
          <div class="mix-legend"><span>선 색 = ${{ dir: '방향', class: '선형(크기)', cargo: '주 화물' }[colorMode()]}:</span>${legend || '—'}</div>
          <div class="mix-legend"><span>선 = 항구 사이 실제 바닷길(searoute)</span><span>화살표 = 짐을 싣고 가는 방향</span><span>라벨 = 주 화물 · 주 선형 · ${monthOn() ? unit() : '연간'} 물동량 · 통상 편도 기간(${periodText()} 출항)</span><span>굵기 = 물동량</span><span>점선 상자 = 해협</span><span>스크롤로 확대·축소, 끌어서 이동</span></div>
          ${risk.legendHtml()}`;
      };
      // One segment per sea lane in view: summed both ways, drawn and labelled
      // in its heavier (laden) direction.
      // How many lanes the map draws. The benchmark lanes always stay in: a small one must not
      // vanish when the view widens from them to every lane.
      const mapMax = () => origin === ALL ? (featuredOn() ? 120 : 400) : 200;
      const withFeatured = list => featuredOn() ? list : [...list.slice(0, mapMax()), ...list.slice(mapMax()).filter(r => featuredLanes().has(r.key))];
      const segmentsFor = () => {
        const rows = origin === ALL ? viewRows() : countryRows().filter(p => p.lane && laneByKey.get(p.lane));
        // Exports and imports can share a lane: one line for each.
        const list = origin === ALL ? withFeatured(laneRows(rows)) : FLOW_DIRS.flatMap(d => laneRows(rows.filter(p => dirOf(p, origin) === d.id)).map(r => ({ ...r, dir: d.id }))).sort((a, b) => b.t - a.t);
        return (origin === ALL ? list : list.slice(0, mapMax())).map(r => {
          const from = r.ab >= r.ba ? r.lane.a : r.lane.b;
          const seg = top1(r.seg);
          // The ship that carries that cargo, not the lane's busiest ship: LNG never goes on a VLCC.
          const cls = top1(sumBy(r.pairs.map(x => x.p).filter(p => p.segment === seg), p => p.class, p => p.sea_t || 0)) || top1(r.cls);
          // A second cargo worth naming on the label (a quarter of the lane or more).
          const seg2 = Object.entries(r.seg).filter(([id, t]) => id !== seg && t >= r.t * 0.25).sort((a, b) => b[1] - a[1])[0]?.[0] || null;
          const key = origin === ALL ? r.key : flowKey(r.pairs[0].p, origin);
          const pairs = [...r.pairs].sort((x, y) => y.p.sea_t - x.p.sea_t).slice(0, 3).map(x => `${name(x.p.origin)}→${name(x.p.destination)} ${segOf(x.p.segment)?.name_ko} ${clsOf(x.p.class)?.class_ko} ${formatMt(x.p.sea_t)}`).join(' / ');
          return {
            key, dir: r.dir, lane: r.lane, from, t: r.t, seg, seg2, cls, active: origin === ALL ? r.key === selLane : key === dest,
            title: `${portName(from)} → ${portName(from === r.lane.a ? r.lane.b : r.lane.a)} · ${unit()} ${formatMt(r.t)} · 주 화물 ${segOf(seg)?.name_ko} · 주 선형 ${clsOf(cls)?.class_ko} · 해로 ${formatNumber(r.lane.distance_nm)}nm · 통상 편도 ${usualText(sailDays(r.lane, cls, from))}\n${pairs}`
          };
        });
      };
      // ---- shared detail bits
      const mrvBurn = c => {
        const years = Object.keys(fuelMarket?.supply || {}).sort();
        return c && fuelMarket?.supply?.[years[years.length - 1]]?.fuel_per_sea_day?.[c.mrv_type]?.[c.mrv_pct];
      };
      const fuelBlock = (lane, clsId) => {
        const eng = window.ShippingBunker?.engine;
        const prices = window.ShippingBunker?.PRICE_DEFAULTS;
        const c = clsOf(clsId);
        const burn = mrvBurn(c);
        if (!eng || !prices || !burn || !(lane?.distance_nm > 0)) return '';
        const v = eng.voyageFuel({ distanceNm: lane.distance_nm, speedKn: c.speed_kn, burnPerSeaDay: burn, ecaSharePct: 5, prices: { vlsfo: prices.vlsfo, mgo: prices.mgo } });
        const detours = Object.entries(lane.closure_detours || {}).filter(([, d]) => !d.no_alternative && d.extra_nm > 100)
          .map(([id, d]) => ({ id, d, x: eng.detourExtra({ extraNm: d.extra_nm, speedKn: c.speed_kn, burnPerSeaDay: burn, priceUsd: prices.vlsfo }) }))
          .sort((a, b) => b.d.extra_nm - a.d.extra_nm).slice(0, 2);
        return `<div class="shipping-callout gflow-fuel"><strong>${escapeHtml(c.class_ko)} 한 척 만재 편도 연료</strong> <small style="color:#94a3b8">(${escapeHtml(c.dwt_ko || '')} · MRV ${escapeHtml(c.mrv_type)} ${escapeHtml(c.mrv_pct)} ${formatNumber(burn, 0)}t/일 · ${formatNumber(c.speed_kn, 1)}노트 · VLSFO $${formatNumber(prices.vlsfo)}/t${prices.basis === 'brent' ? ` · 브렌트 $${formatNumber(prices.brent.value, 2)} 연동 추정` : ' 가정'})</small><br>
          ${c.mrv_note_ko ? `<small style="color:#94a3b8">${escapeHtml(c.mrv_note_ko)}</small><br>` : ''}${formatNumber(lane.distance_nm)}nm · 순항해 약 ${formatNumber(v.seaDays, 1)}일 · 연료 ${formatNumber(v.fuelT, 0)}t · <strong>$${formatNumber(v.costUsd / 1e6, 2)}M</strong> <small style="color:#94a3b8">(한 번에 약 ${formatMt(c.cargo_t)} · 돌아올 땐 빈 배)</small>
          ${detours.map(({ id, d, x }) => `<br>${escapeHtml(corridorName(id))} 막히면: +${formatNumber(d.extra_nm)}nm · +${formatNumber(x.days, 1)}일 · 연료 +${formatNumber(x.fuelT, 0)}t · <strong>+$${formatNumber(x.costUsd / 1e6, 2)}M</strong>`).join('')}
          ${lngFuelLines(c, v, burn)}
          <br><button type="button" class="shipping-link-button" data-gflow-goto="shipping_bunker">벙커 계산기에서 배 크기·속도·가격 바꿔 보기 →</button></div>`;
      };
      // LNG carriers can burn their own cargo (boil-off): the same energy priced as LNG.
      const lngFuelLines = (c, v, burn) => {
        if (c.family === 'lpg') return '<br><small style="color:#94a3b8">LPG선은 대부분 중유를 땝니다. LPG 이중연료 VLGC는 일부 신조선뿐이라 위 VLSFO 계산을 씁니다.</small>';
        if (c.family !== 'lng') return '';
        const mj = v.fuelT * LNG_FUEL.vlsfoMjPerT;
        const lngT = mj / LNG_FUEL.lngMjPerT;
        const cost = lngT * LNG_FUEL.mmbtuPerT * lngPrice;
        const needPerDay = burn * LNG_FUEL.vlsfoMjPerT / LNG_FUEL.lngMjPerT;
        const cargoT = c.cargo_t || LNG_FUEL.cargoT;   // 선형별 화물량(스팀 6.5만t ~ Q-Max 11.7만t)
        const bogPerDay = cargoT * LNG_FUEL.natBogPerDay;
        return `<br><strong>화물 LNG(증발가스)로 때면:</strong> LNG ${formatNumber(lngT, 0)}t ≈ ${formatNumber(lngT * LNG_FUEL.mmbtuPerT, 0)} MMBtu × $<input type="number" step="0.1" min="0" value="${lngPrice}" data-bflow-lngprice style="width:60px;background:#0b1220;color:#f1f5f9;border:1px solid #334155;border-radius:4px;padding:1px 4px">/MMBtu = <strong>$${formatNumber(cost / 1e6, 2)}M</strong>
          <br><small style="color:#94a3b8">기본 가격 = 헨리허브 ${hh ? `$${formatNumber(hh.value, 2)} (${escapeHtml(hh.period)})` : '자료 없음'} × 1.15 + $2.5 (미국 FOB 근사). 도착지 가치(JKM·TTF)로 보려면 숫자를 바꾸세요. 하루 필요량 LNG 약 ${formatNumber(needPerDay, 0)}t vs 자연 증발(화물 ${formatNumber(cargoT / 1000, 0)}천t × 0.1%/일) 약 ${formatNumber(bogPerDay, 0)}t — 증발가스로 추진을 ${bogPerDay >= needPerDay ? '대부분 감당' : `${formatPct(bogPerDay / needPerDay * 100, 0)}까지 감당`}. 에너지 환산: VLSFO 41 MJ/kg, LNG 48 MJ/kg, 51.7 MMBtu/t.</small>`;
      };
      // Why this lane is not the shortest: the ship does not fit a canal, or the canal saves too little to pay for.
      const avoidsNote = (lane, clsId) => {
        const base = lane?.avoids?.length ? laneByKey.get(`${lane.a}|${lane.b}`) : null;
        if (!base) return '';
        const size = asArray(clsOf(clsId)?.restrictions).filter(id => base.corridors.includes(id));
        const extra = lane.distance_nm - base.distance_nm;
        const canals = ['suez', 'panama'].filter(id => base.corridors.includes(id)).map(corridorName).join('·');
        return `<p class="shipping-note"><strong>운하 대신 돌아가는 길:</strong> ${size.length
          ? size.map(r => `${escapeHtml(corridorName(r))} — ${escapeHtml(mix.vessel_restrictions_ko?.[r] || '통과 불가')}`).join(' · ')
          : `${escapeHtml(canals)}로 가도 ${formatNumber(extra)}nm(${formatPct(extra / base.distance_nm * 100, 1)})밖에 줄지 않아 통행료를 내지 않고 돌아간다고 봤습니다.`}</p>`;
      };
      const corridorLine = (lane, clsId) => {
        const crossed = asArray(lane?.corridors);
        const fam = clsOf(clsId)?.family;
        const off = crossed.map(id => ({ id, o: observed(id, fam) })).filter(x => x.o && x.o.vs_baseline < 0.67 && x.id !== 'cape_good_hope');
        return `<p class="shipping-note"><strong>지나는 해협·회랑:</strong> ${crossed.length ? crossed.map(id => escapeHtml(corridorName(id))).join(' · ') : '없음 (열린 바다)'}</p>
          ${off.length ? `<div class="shipping-callout"><strong>지금 실제 통항:</strong> ${off.map(x => `${escapeHtml(corridorName(x.id))} ${fam === 'dry' ? '벌크선' : '탱커'}이 최단 항로 기준의 약 ${formatPct(x.o.vs_baseline * 100, 0)}`).join(' · ')}만 지나고 있습니다. 이 화물의 상당 부분은 다른 길로 돌거나 줄었을 수 있습니다.</div>` : ''}`;
      };
      const chipsOf = (obj, kind) => {
        const total = Object.values(obj).reduce((s, v) => s + v, 0);
        return Object.entries(obj).filter(([, t]) => t > 0).sort((a, b) => b[1] - a[1]).map(([id, t]) => {
          const meta = kind === 'cls' ? clsOf(id) : segOf(id);
          return `<span class="shipping-chip"><i class="mix-dot" style="background:${meta?.color}"></i>${escapeHtml(kind === 'cls' ? meta?.class_ko || id : meta?.name_ko || id)} ${formatMt(t)}${total ? ` (${formatPct(t / total * 100, 0)})` : ''}</span>`;
        }).join('');
      };
      const routeChip = p => p.route ? `<span class="shipping-chip" title="${escapeHtml(routeOf(p.route)?.name_ko || '')}">${escapeHtml(routeOf(p.route)?.code || '대표 항로')}</span>` : '';
      const sailDays = (lane, clsId, from) => usualDays(lane.distance_nm, clsOf(clsId)?.speed_kn || 12.5, lane, clsId, undefined, from); // usual days in the chosen month

      const laneDetail = row => {
        if (!row) return '<p class="shipping-empty">지도의 선이나 표의 행을 고르면 그 항로가 나옵니다.</p>';
        const { lane } = row;
        const [a, b] = [portName(lane.a), portName(lane.b)];
        const main = top1(row.cls);
        const list = forward => row.pairs.filter(x => x.forward === forward).sort((x, y) => y.p.sea_t - x.p.sea_t).slice(0, 4)
          .map(x => `${escapeHtml(name(x.p.origin))}→${escapeHtml(name(x.p.destination))} ${escapeHtml(segOf(x.p.segment)?.name_ko || '')} ${formatMt(x.p.sea_t)} <small>${escapeHtml(clsOf(x.p.class)?.class_ko || '')}</small> ${routeChip(x.p)}`).join('<br>') || '—';
        return `
          <h3 class="mix-pair-title">${escapeHtml(a)} ↔ ${escapeHtml(b)}</h3>
          <div class="shipping-kpi-grid mix-pair-kpis">
            ${kpi(`${a} → ${b}`, row.ab ? formatMt(row.ab) : '없음', row.ab ? '' : '이 방향은 빈 배(밸러스트)로만')}
            ${kpi(`${b} → ${a}`, row.ba ? formatMt(row.ba) : '없음', row.ba ? '' : '이 방향은 빈 배(밸러스트)로만')}
            ${kpi(`항차 (${unit()})`, formatNumber(row.voyages, 0), `필요 선박 약 ${formatNumber(row.ships, 0)}척 (왕복·하역 포함)`)}
            ${kpi('바닷길', `${formatNumber(lane.distance_nm)}nm`, `${clsOf(main)?.class_ko || ''} 통상 편도 ${usualText(sailDays(lane, main, row.ab >= row.ba ? lane.a : lane.b))}`)}
          </div>
          <div>${chipsOf(row.cls, 'cls')}</div><div>${chipsOf(row.seg, 'seg')}</div>
          <div class="mix-map-grid" style="margin:8px 0"><p class="shipping-note" style="margin:0"><strong>${escapeHtml(a)} → ${escapeHtml(b)}</strong><br>${list(true)}</p><p class="shipping-note" style="margin:0"><strong>${escapeHtml(b)} → ${escapeHtml(a)}</strong><br>${list(false)}</p></div>
          ${avoidsNote(lane, main)}
          ${corridorLine(lane, main)}
          ${risk.noteFor([lane])}
          ${fuelBlock(lane, main)}`;
      };
      const pairDetail = row => {
        if (!row) return '<p class="shipping-empty">흐름이나 표의 행을 고르면 그 국가 쌍이 나옵니다.</p>';
        const [o, d] = row.dir === 'in' ? [row.iso3, origin] : [origin, row.iso3];
        const parents = [...new Set(row.pairs.map(p => p.parent))];
        const sizesOf = p => Object.values(asArray(p.mix).reduce((acc, m) => { const x = acc[m.class] || (acc[m.class] = { ...m, share: 0 }); x.share += m.share; return acc; }, {}));
        const mixLine = p => sizesOf(p).length > 1
          ? `<br>선형 구성: ${sizesOf(p).map(m => `<i class="mix-dot" style="background:${clsOf(m.class)?.color}"></i>${escapeHtml(clsOf(m.class)?.class_ko || m.class)} ${formatPct(m.share * 100, 0)}${m.tc ? ` (${escapeHtml(m.tc)})` : ''}`).join(' · ')} <small style="color:#64748b">(${p.mix.some(m => m.class === 'vloc') ? '발레막스 몫은 가정값' : '선적항 PortWatch 기항당 적재량으로 보정'})</small>` : '';
        const cards = parents.sort((x, y) => y.t - x.t).map(p => {
          const lane = laneByKey.get(p.lane);
          return `<div class="shipping-note" style="border-left:3px solid ${clsOf(p.class)?.color || segOf(p.segment)?.color};padding-left:8px">
            <strong>${escapeHtml(segOf(p.segment)?.name_ko || p.segment)}</strong> ${unit()} ${formatMt(p.t)} ${routeChip(p)}
            <small style="color:#94a3b8">${p.basis === 'mirror_imports' ? '도착국 수입 신고(미러)' : '출발국 수출 신고'} · ${monthOn() ? `나라 쌍 배분은 ${escapeHtml(p.year)}년 기준` : `${escapeHtml(p.year)}년`}</small><br>
            ${p.sea_share !== undefined ? `해상 몫 ${formatPct(p.sea_share * 100, 0)} — ${escapeHtml(p.sea_note_ko || '')}<br>` : ''}
            ${lane ? `<strong>${escapeHtml(clsOf(p.class)?.class_ko || '')}</strong> <small>${escapeHtml(clsOf(p.class)?.dwt_ko || '')}</small> · ${unit()} ${formatNumber(p.voyages, 0)}항차 · 약 ${formatNumber(p.ships, 1)}척 · ${escapeHtml(portName(p.from_port))} → ${escapeHtml(portName(p.to_port))} ${formatNumber(p.distance_nm)}nm${p.split ? ' <small>(여러 항구로 나눔 — 가장 큰 구간)</small>' : ''}${mixLine(p)}` : p.sea_share === 0 ? '바다로 가지 않음' : '해로 미계산'}
          </div>${lane ? avoidsNote(lane, p.class) + corridorLine(lane, p.class) : ''}`;
        }).join('');
        const top = row.pairs.filter(p => p.lane).sort((x, y) => y.sea_t - x.sea_t)[0];
        return `<h3 class="mix-pair-title">${escapeHtml(name(o))} → ${escapeHtml(name(d))}</h3>
          <div class="shipping-kpi-grid mix-pair-kpis">
            ${kpi(`벌크 물동량 (${unit()})`, formatMt(row.t), filterLabel())}
            ${kpi('그중 바다', formatMt(row.sea_t), row.sea_t < row.t ? '파이프라인·육로 몫 제외' : '')}
          </div><div>${chipsOf(row.cls, 'cls')}</div>${cards}${risk.noteFor([...new Set(row.pairs.map(p => laneByKey.get(p.lane)).filter(Boolean))])}${top ? fuelBlock(laneByKey.get(top.lane), top.class) : ''}`;
      };
      // Russia loads from the Baltic, the Black Sea and the Pacific, and the model books each
      // cargo to one of them: show how long the same trip takes from the others.
      const otherLoadPorts = m => {
        if (ports.get(m.from)?.iso3 !== 'RUS') return '';
        const list = [...ports.values()].filter(p => p.iso3 === 'RUS' && p.id !== m.from && p.id !== 'RUS_YAM')
          .map(p => ({ p, lane: laneByKey.get(`${p.id}|${m.to}`) || laneByKey.get(`${m.to}|${p.id}`) })).filter(x => x.lane);
        return list.length ? `<p class="shipping-note"><strong>다른 선적항에서 떠나면:</strong> ${list.map(({ p, lane }) => `${escapeHtml(p.port_ko)} ${formatNumber(lane.distance_nm)}nm · ${usualText(sailDays(lane, m.cls, p.id))}`).join(' / ')} <small>(모델은 화물마다 러시아 항구 하나를 대표로 씁니다)</small></p>` : '';
      };
      // Voyage box: one row per laden direction and ship size on the chosen lane(s).
      const voyageBox = (list, hint) => {
        const port = mix.port_days_per_round_trip || 5;
        const acc = new Map();
        list.filter(p => p.lane && laneByKey.get(p.lane)).forEach(p => {
          const key = `${p.from_port}|${p.to_port}|${p.class}|${p.lane}`;
          const row = acc.get(key) || { from: p.from_port, to: p.to_port, cls: p.class, lane: laneByKey.get(p.lane), t: 0, voyages: 0, ships: 0, seg: {}, merged: false };
          row.merged = row.merged || (p.split && !byPort());
          row.t += p.sea_t || 0; row.voyages += p.voyages || 0; row.ships += p.ships || 0;
          row.seg[p.segment] = (row.seg[p.segment] || 0) + (p.sea_t || 0);
          acc.set(key, row);
        });
        const rows = [...acc.values()].sort((a, b) => b.t - a.t);
        const m = rows[0];
        if (!m) return '';
        const kn = r => clsOf(r.cls)?.speed_kn || 12.5;
        const cycle = r => voyageCycle(r.lane.distance_nm, kn(r), port, r.lane, r.cls);
        const c = clsOf(m.cls);
        return flowVoyageBox({
          title: `${portName(m.from)} → ${portName(m.to)}`, hint,
          tiles: `${kpi('거리 (편도)', `${formatNumber(m.lane.distance_nm)}nm`, `약 ${formatNumber(m.lane.distance_nm * 1.852, 0)}km`)}
            ${kpi(`통상 기간 (만재 편도 · ${periodText()} 출항)`, usualText(sailDays(m.lane, m.cls, m.from)), `${c?.class_ko || ''} ${formatNumber(kn(m), 1)}노트 · 바다가 잔잔하면 ${preciseDays(seaDaysAt(m.lane.distance_nm, kn(m)))}일, ${isWeek() ? `${seaWeek.month}월에` : ''} 거친 날엔 ${preciseDays(roughDays(m.lane.distance_nm, kn(m), m.lane, m.cls))}일`)}
            ${kpi('왕복 1항차', `약 ${dayText(cycle(m))}일`, `만재 편도 + 빈 배 귀항 + 하역 ${formatNumber(port, 0)}일 · 한 척이 1년에 약 ${formatNumber(365 / cycle(m), 1)}번`)}
            ${kpi(`항차 (${unit()})`, `약 ${formatNumber(m.voyages, m.voyages < 10 ? 1 : 0)}항차`, `한 번에 약 ${formatMt(c?.cargo_t)} · ${gapText(m.voyages)} 출항`)}
            ${kpi('필요 선박', `약 ${formatNumber(m.ships, m.ships < 10 ? 1 : 0)}척`, monthOn() ? '그 달의 속도로 이 방향·이 선형을 나를 때 (날씨 여유 제외)' : '이 방향·이 선형을 1년 내내 나를 때 (날씨 여유 제외)')}`,
          months: monthStrip(m.lane.distance_nm, kn(m), m.lane, m.cls, m.from),
          rows: table(['방향·선형', '화물', { label: '거리', align: 'right' }, { label: '통상 편도', align: 'right' }, { label: '왕복 1항차', align: 'right' }, { label: `물동량 (${unit()})`, align: 'right' }, { label: `항차 (${unit()})`, align: 'right' }, { label: '출항 간격', align: 'right' }],
            rows.slice(0, 10).map(r => `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(portName(r.from))} → ${escapeHtml(portName(r.to))}<br><small><i class="mix-dot" style="background:${clsOf(r.cls)?.color}"></i>${escapeHtml(clsOf(r.cls)?.class_ko || '')} · ${formatNumber(kn(r), 1)}노트</small></td>
              <td><small>${Object.entries(r.seg).sort((a, b) => b[1] - a[1]).map(([id]) => escapeHtml(segOf(id)?.name_ko || id)).join(', ')}</small></td>
              <td style="text-align:right">${formatNumber(r.lane.distance_nm)}nm</td>
              <td style="text-align:right">${usualText(sailDays(r.lane, r.cls, r.from))}</td>
              <td style="text-align:right">약 ${dayText(cycle(r))}일</td>
              <td style="text-align:right">${formatMt(r.t)}</td>
              <td style="text-align:right">${formatNumber(r.voyages, r.voyages < 10 ? 1 : 0)}</td>
              <td style="text-align:right">${gapText(r.voyages)}</td></tr>`).join('')) + (rows.length > 10 ? `<p class="shipping-note">물동량 상위 10개 · 전체 ${formatNumber(rows.length)}개</p>` : ''),
          notes: `${m.merged ? `<p class="shipping-note"><strong>${escapeHtml(splitNames())}은 여러 항구로 나뉩니다.</strong> 여기 물동량은 두 나라 전체이고, 거리·기간은 가장 큰 항구 구간의 값입니다. 화물에서 그 화물을 고르면 항구별로 나옵니다.</p>` : ''}${byPort() && list.some(p => p.split) ? '<p class="shipping-note"><strong>항구별 물동량은 추정치입니다.</strong> 나라 사이 물동량(공식 통계)을 항만별 처리 비율로 나눴습니다.</p>' : ''}${otherLoadPorts(m)}${VOYAGE_REFS.bulk.filter(x => rows.some(q => x.from === q.from && x.to.test(q.to) && x.cls.test(q.cls) && (!x.via || asArray(q.lane.corridors).includes(x.via)))).map(voyageRef).join('')}${detourDays(m.lane, kn(m), corridorName, id => (observed(id, c?.family)?.vs_baseline ?? 1) < 0.67)}
            <p class="shipping-note">거리는 대표 항구 사이 최단 바닷길, 통상 기간은 거리 ÷ 선형별 대표 속도 + ${isWeek() ? '이번 주' : '그 달'}의 날씨 여유 ${formatPct(seaMargin(m.lane, m.cls, undefined, m.from).typical * 100, 1)}, 항차는 ${monthOn() ? unit() : '연간'} 물동량 ÷ 한 번 적재량으로 계산한 값입니다. 선적 대기·체선은 넣지 않아 실제 왕복은 더 걸립니다. ${seaNote()}</p>`
        });
      };
      const voyageHtml = () => {
        if (origin !== ALL) return voyageBox(byPartner().find(r => r.key === dest)?.pairs || []);
        const lr = laneRows(viewRows());
        const row = lr.find(r => r.key === selLane) || lr[0];
        return row ? voyageBox(row.pairs.map(x => x.p), pick && row.key !== selLane ? '이 묶음에서 가장 큰 바닷길입니다. 지도에서 다른 선을 누르면 그 항로로 바뀝니다.' : '') : '';
      };
      const daysCell = (lane, clsId, from) => `<td style="text-align:right;white-space:nowrap">${lane ? usualText(sailDays(lane, clsId, from)) : '—'}</td>`;

      // A regional pick (브라질 → 중국 ...): both directions, by size and cargo.
      const pickDetail = () => {
        const ps = pickSets(pick);
        const rows = drawn();
        const go = rows.filter(p => ps.A.has(p.origin) && ps.B.has(p.destination));
        const back = rows.filter(p => ps.B.has(p.origin) && ps.A.has(p.destination));
        const sum = (list, k) => list.reduce((s, p) => s + (p[k] || 0), 0);
        const lanesUsed = laneRows([...go, ...back]);
        const main = lanesUsed[0];
        const corr = {};
        lanesUsed.forEach(l => asArray(l.lane.corridors).forEach(id => { corr[id] = (corr[id] || 0) + l.t; }));
        const seaTotal = lanesUsed.reduce((s, l) => s + l.t, 0);
        const [aName, bName] = ps.r.label.split(/\s*[→↔]\s*/);
        const named = Object.entries(sumBy([...go, ...back].filter(p => p.route), p => p.route, p => p.sea_t)).sort((a, b) => b[1] - a[1]);
        return `
          <h3 class="mix-pair-title">${escapeHtml(ps.r.label)}</h3>
          <div class="shipping-kpi-grid mix-pair-kpis">
            ${kpi(`${aName} → ${bName}`, formatMt(sum(go, 'sea_t')), `항차 ${formatNumber(sum(go, 'voyages'), 0)} · 약 ${formatNumber(sum(go, 'ships'), 0)}척`)}
            ${kpi(`${bName} → ${aName}`, back.length ? formatMt(sum(back, 'sea_t')) : '없음', back.length ? `항차 ${formatNumber(sum(back, 'voyages'), 0)}` : '빈 배로 돌아감')}
          </div>
          <p class="shipping-note" style="margin-bottom:4px"><strong>선형별</strong></p><div>${chipsOf(sumBy(go, p => p.class, p => p.sea_t), 'cls')}</div>
          <p class="shipping-note" style="margin-bottom:4px"><strong>화물별</strong></p><div>${chipsOf(sumBy(go, p => p.segment, p => p.sea_t), 'seg')}</div>
          ${named.length ? `<p class="shipping-note"><strong>운임지수·대표 항로:</strong> ${named.map(([id, t]) => `${escapeHtml(routeOf(id)?.code || '')} ${escapeHtml(routeOf(id)?.name_ko || id)} (${escapeHtml(clsOf(routeOf(id)?.class)?.class_ko || '')}) ${formatMt(t)}`).join(' · ')}</p>` : ''}
          <p class="shipping-note"><strong>지나는 해협·회랑 (해상 물동량 중 비중):</strong> ${Object.keys(corr).length ? Object.entries(corr).sort((a, b) => b[1] - a[1]).map(([id, t]) => `${escapeHtml(corridorName(id))} ${formatPct(t / seaTotal * 100, 0)}`).join(' · ') : '없음 (열린 바다)'}</p>
          ${risk.noteFor(lanesUsed.map(l => l.lane))}
          ${main ? `<p class="shipping-note" style="margin-bottom:4px">가장 큰 바닷길: ${escapeHtml(portName(main.lane.a))} ↔ ${escapeHtml(portName(main.lane.b))}</p>${avoidsNote(main.lane, top1(main.cls))}${fuelBlock(main.lane, top1(main.cls))}` : ''}`;
      };

      // ---- panels below the map
      const classPanel = () => {
        const typeRows = shipTypes.filter(t => type === 'all' || t.id === type).map(t => {
          const groups = t.subs ? t.subs.filter(x => type !== t.id || sub === 'all' || x.id === sub).map(x => ({ label: `${t.name_ko} · ${x.name_ko}`, fam: x.id, sub: x.id })) : [{ label: t.name_ko, fam: BULK_FAMILIES[t.id][0], sub: null }];
          return groups.map(g => {
            const list = classes.filter(c => c.family === g.fam);
            const total = list.reduce((s, c) => s + (c.totals?.sea_t || 0), 0);
            return `<tr><td colspan="6" style="font-weight:600;color:#f1f5f9;padding-top:12px">${escapeHtml(g.label)} <small style="color:#64748b">${formatMt(total)}</small></td></tr>` + list.map(c => {
              const tt = c.totals || {};
              return `<tr data-bflow-class="${escapeHtml(c.id)}" data-bflow-row-type="${escapeHtml(t.id)}" data-bflow-row-sub="${escapeHtml(g.sub || 'all')}" style="cursor:pointer"${cls === c.id ? ' class="is-selected"' : ''}>
                <td style="padding-left:16px"><i class="mix-dot" style="background:${c.color}"></i>${escapeHtml(c.class_ko)}<br><small style="color:#64748b">${escapeHtml(c.dwt_ko || '')} · 한 번에 약 ${formatMt(c.cargo_t)}</small></td>
                <td style="text-align:right;font-weight:600">${tt.sea_t ? formatMt(tt.sea_t) : '—'}</td>
                <td>${chipsOf(tt.by_segment || {}, 'seg') || '—'}</td>
                <td style="text-align:right">${tt.voyages ? formatNumber(tt.voyages, 0) : '—'}</td>
                <td style="text-align:right">${tt.ship_years ? `약 ${formatNumber(tt.ship_years, 0)}척` : '—'}</td>
                <td><small>${asArray(c.restrictions).map(r => escapeHtml(corridorName(r))).join('·') ? `${asArray(c.restrictions).map(r => escapeHtml(corridorName(r))).join('·')} 못 지남` : ''}</small></td></tr>`;
            }).join('');
          }).join('');
        }).join('');
        return panel('BY SHIP TYPE AND SIZE', '선종·크기별 — 어떤 배가 무엇을 얼마나', `
          ${table(['선형', { label: '해상 물동량 (연)', align: 'right' }, '주로 싣는 화물', { label: '항차 (연)', align: 'right' }, { label: '필요 선박', align: 'right' }, '통로 제약'], typeRows)}
          <p class="shipping-note">행을 누르면 그 선형만 지도에 남습니다. 필요 선박 = 항차 × (만재 편도 + 빈 배 귀항 + 하역 ${formatNumber(mix.port_days_per_round_trip)}일) ÷ 365 — 그 물량을 1년 내내 나르는 데 드는 배 수입니다(실제 선대가 아님).</p>
          <p class="shipping-note">${escapeHtml(mix.routes_note_ko || '')}${mix.class_mix_note_ko ? ` 선형 배분: ${escapeHtml(mix.class_mix_note_ko)}` : ''} 운임지수 코드가 없는 항로는 지수에는 없지만 물동량이 큰 '주요 흐름'입니다.</p>
          ${segs.filter(s => s.note_ko).map(s => `<p class="shipping-note"><strong>${escapeHtml(s.name_ko)}:</strong> ${escapeHtml(s.note_ko)}</p>`).join('')}`,
          badge('공식 통계 + 대표 선형 배정', 'estimated', 'UN Comtrade 연간 순중량 · Baltic 지수 항로 정의'));
      };

      // Tonnage-weighted usual days: sum this over flows, divide by their tonnes.
      const avgDaysPart = p => { const lane = laneByKey.get(p.lane); return lane ? sailDays(lane, p.class, p.from_port) * (p.sea_t || 0) : 0; };
      const tcPanel = () => {
        const want = new Set(classesNow().map(c => c.id));
        const baskets = tcBaskets.filter(bk => want.has(bk.class) && (cls === 'all' || bk.class === cls));
        if (!baskets.length) return '';
        const stat = id => allPairs.filter(p => p.tc === id).reduce((acc, p) => {
          acc.t += p.sea_t || 0; acc.v += p.voyages || 0; acc.s += p.ships || 0; acc.d += avgDaysPart(p);
          acc.seg[p.segment] = (acc.seg[p.segment] || 0) + (p.sea_t || 0);
          acc.pairs[`${p.origin}→${p.destination}`] = (acc.pairs[`${p.origin}→${p.destination}`] || 0) + (p.sea_t || 0);
          return acc;
        }, { t: 0, v: 0, s: 0, d: 0, seg: {}, pairs: {} });
        const body = baskets.map(bk => {
          const list = tcRoutes.filter(r => r.basket === bk.id).map(r => ({ r, x: stat(r.id) }));
          const max = Math.max(1, ...list.map(l => l.x.t));
          return `<h3 class="mix-pair-title" style="margin-top:14px"><i class="mix-dot" style="background:${clsOf(bk.class)?.color}"></i>${escapeHtml(bk.name_ko)}</h3>
            ${list.length ? table(['코드', '항로 정의', { label: '가중치', align: 'right' }, `모델 물동량 (${unit()})`, { label: '항차', align: 'right' }, { label: '배', align: 'right' }, { label: '평균 통상 편도', align: 'right' }, '주 화물 · 주요 국가 쌍'],
              list.map(({ r, x }) => `<tr data-bflow-tc="${escapeHtml(r.id)}" style="cursor:pointer"${tc === r.id ? ' class="is-selected"' : ''}>
                <td style="font-weight:600;color:#f1f5f9">${escapeHtml(r.id)}</td>
                <td><small>${escapeHtml(r.def_ko)}</small></td>
                <td style="text-align:right">${r.weight ? formatPct(r.weight * 100, 1) : '—'}</td>
                <td>${x.t ? `<span class="gflow-bar"><i style="width:${Math.max(2, x.t / max * 100).toFixed(1)}%;background:${clsOf(bk.class)?.color}"></i></span> ${formatMt(x.t)}` : '<small style="color:#64748b">모델 화물 없음 (비료·철강 등)</small>'}</td>
                <td style="text-align:right">${x.t ? formatNumber(x.v, 0) : '—'}</td>
                <td style="text-align:right">${x.t ? `약 ${formatNumber(x.s, 0)}척` : '—'}</td>
                <td style="text-align:right;white-space:nowrap">${x.t ? usualText(x.d / x.t) : '—'}</td>
                <td><small>${x.t ? `${escapeHtml(segOf(top1(x.seg))?.name_ko || '')} · ${Object.entries(x.pairs).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([k]) => k.split('→').map(name).join('→')).map(escapeHtml).join(', ')}` : ''}</small></td></tr>`).join(''))
              : ''}
            <p class="shipping-note">${escapeHtml(bk.note_ko || '')}</p>`;
        }).join('');
        return panel('BALTIC TIMECHARTER BASKETS', 'BDI 선형별 TC 바스켓 — 각 항로에 해당하는 흐름', `
          ${body}
          <p class="shipping-note">${escapeHtml(mix.tc_note_ko || '')} 행을 누르면 그 항로에 해당하는 흐름만 지도에 남습니다.</p>`,
          badge('항로 정의 대응', 'neutral', 'Baltic Exchange 지수 구성 · 모델 흐름'));
      };

      const routePanel = () => {
        const fams = familiesNow();
        const segOk = new Set(segsNow());
        const rows = routes.filter(r => (!fams || fams.includes(clsOf(r.class)?.family)) && r.segments.some(s => segOk.has(s)) && (cls === 'all' || r.class === cls)).map(r => {
          const ps = allPairs.filter(p => p.route === r.id && p.lane);
          const t = ps.reduce((s, p) => s + p.sea_t, 0);
          const dist = t ? ps.reduce((s, p) => s + p.distance_nm * p.sea_t, 0) / t : null;
          return { r, t, voyages: ps.reduce((s, p) => s + p.voyages, 0), ships: ps.reduce((s, p) => s + p.ships, 0), dist, days: t ? ps.reduce((s, p) => s + avgDaysPart(p), 0) / t : null };
        }).sort((a, b) => b.t - a.t);
        return panel('BENCHMARK ROUTES', '대표 항로 — 운임지수 구간과 주요 흐름', `
          ${table(['코드', '항로', '선형', { label: `해상 물동량 (${unit()})`, align: 'right' }, { label: '항차', align: 'right' }, { label: '필요 선박', align: 'right' }, { label: '평균 거리', align: 'right' }, { label: '평균 통상 편도', align: 'right' }],
            rows.map(({ r, t, voyages, ships, dist, days }) => `<tr data-bflow-baltic="${escapeHtml(r.id)}" style="cursor:pointer"${baltic === r.id ? ' class="is-selected"' : ''}>
              <td style="font-weight:600;color:#f1f5f9">${escapeHtml(r.code || '—')}</td>
              <td>${escapeHtml(r.name_ko)}</td>
              <td><i class="mix-dot" style="background:${clsOf(r.class)?.color}"></i>${escapeHtml(clsOf(r.class)?.class_ko || r.class)}</td>
              <td style="text-align:right;font-weight:600">${t ? formatMt(t) : '<small style="color:#64748b">흐름 없음</small>'}</td>
              <td style="text-align:right">${t ? formatNumber(voyages, 0) : '—'}</td>
              <td style="text-align:right">${t ? `약 ${formatNumber(ships, 0)}척` : '—'}</td>
              <td style="text-align:right">${dist ? `${formatNumber(dist)}nm` : '—'}</td>
              <td style="text-align:right;white-space:nowrap">${days ? usualText(days) : '—'}</td></tr>`).join(''))}
          <p class="shipping-note">코드는 Baltic Exchange 운임지수 구간(C=케이프사이즈 건화물, TD=더티 탱커, TC=클린 탱커)입니다. 그 구간을 정의하는 선형을 이 나라 쌍의 대표 선형으로 씁니다. '흐름 없음'은 그 구간의 교역이 통계에 없다는 뜻입니다(예: TD17 러시아 발트해 → 유럽은 EU 원유 금수 이후 끊김). 행을 누르면 그 항로만 지도에 남습니다.</p>`,
          badge('대표 선형 배정', 'neutral', 'Baltic Exchange 지수 구간 정의'));
      };

      const corridorPanel = () => {
        const rows = corridorCells().filter(r => r.t > 0).sort((a, b) => b.t - a.t);
        const obsCell = id => obsParts(id).join('<br>') || '<small style="color:#64748b">관측 없음</small>';
        return panel('CORRIDORS', `해협·회랑별 — ${filterLabel()}이 지나는 곳과 막히면`, `
          ${table(['해협·회랑', { label: '지나는 물동량 (연)', align: 'right' }, '선형 구성', '막히면', { label: '지금 실제 통항 (PortWatch)', align: 'right' }],
            rows.map(({ c, t, stranded, ships, nm, byCls }) => `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(c.name_ko)}</td>
              <td style="text-align:right;font-weight:600">${formatMt(t)}</td>
              <td><span class="gflow-bar" style="display:inline-flex;width:120px">${Object.entries(byCls).sort((a, b) => b[1] - a[1]).map(([id, v]) => `<i style="width:${(v / t * 100).toFixed(1)}%;background:${clsOf(id)?.color}" title="${escapeHtml(clsOf(id)?.class_ko || id)} ${formatMt(v)}"></i>`).join('')}</span></td>
              <td><small>${stranded > t * 0.5 ? `<strong style="color:#f87171">우회로 없음</strong> — ${formatMt(stranded)} 묶임` : `${escapeHtml(c.via_ko || '우회')}${nm ? ` +${formatNumber(nm)}nm` : ''}${ships >= 1 ? ` · 배 약 ${formatNumber(ships, 0)}척 더 필요` : ''}${stranded ? ` · ${formatMt(stranded)} 묶임` : ''}`}</small></td>
              <td style="text-align:right"><small>${obsCell(c.id)}</small></td></tr>`).join(''))}
          <p class="shipping-note">왼쪽은 모든 화물이 (그 선형이 지날 수 있는) 최단 바닷길로 간다고 볼 때의 값입니다. '배 더 필요'는 우회로 늘어난 왕복 일수만큼 같은 물량을 실으려면 추가로 필요한 배입니다. 오른쪽은 PortWatch가 관측한 최근 1년 벌크선·탱커 통항을 모델과 비교해 ${escapeHtml(asArray(mix.observed_check?.baseline_corridors).map(corridorName).join('·'))}의 평소 비율로 나눈 값입니다 — 비료·철강 같은 다른 벌크와 대상국 밖 교역이 섞여 있어 참고용입니다. ${escapeHtml(mix.observed_check?.note_ko || '')}</p>`,
          badge('관측 + 계산', 'estimated', 'Comtrade × searoute · PortWatch 해협 통항'));
      };

      const sizePanel = () => {
        const rows = asArray(mix.size_calibration?.ports).filter(r => {
          const fams = familiesNow();
          return !fams || (r.kind === 'dry_bulk' ? fams.includes('dry') : fams.some(f => f === 'dirty' || f === 'clean'));
        }).sort((a, b) => b.tonnes - a.tonnes);
        if (!rows.length) return '';
        return panel('OBSERVED SHIP SIZE', '선적 항구에서 관측한 배 크기로 선형을 섞음', `
          ${table(['선적 항구', '선종', 'PortWatch 항구', { label: '기항 (1년)', align: 'right' }, { label: '관측 1회 적재량', align: 'right' }, { label: '대표 선형만 썼을 때', align: 'right' }, '조정'],
            rows.map(r => `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(portName(r.port))}</td>
              <td>${r.kind === 'dry_bulk' ? '벌크선' : '탱커'}</td>
              <td><small>${escapeHtml(asArray(r.portwatch).join(', '))}</small></td>
              <td style="text-align:right">${formatNumber(r.calls)}</td>
              <td style="text-align:right;font-weight:600">${formatMt(r.observed_t_per_call)}${r.bias && Math.abs(r.bias - 1) > 0.01 && !r.reference ? `<br><small style="color:#64748b">편향 보정 ${formatMt(r.target_t_per_call)}</small>` : ''}</td>
              <td style="text-align:right">${formatMt(r.model_t_per_call_before)}</td>
              <td><small>${r.skipped === 'port_mix' ? '<span style="color:#94a3b8">관측 대신 항구별 선형 가정 사용</span>' : r.skipped === 'reference' ? `<strong>기준 항구</strong> — 관측 편향 ${formatNumber(r.bias, 2)}배를 여기서 잼` : r.skipped === 'thin_sample' ? `<span style="color:#94a3b8">관측 표본 부족 (모델 물량이 관측의 ${formatNumber(r.coverage, 1)}배) — 대표 선형 유지</span>` : r.skipped === 'mixed_port' ? `<span style="color:#94a3b8">다른 화물 위주 항구 — 대표 선형 유지</span>` : r.shift === 0 ? '맞음 (±5%)' : `물량 ${formatPct(r.share * 100, 0)}를 한 단계 ${r.shift < 0 ? '작은' : '큰'} 선형으로${r.share >= 1 ? ' (끝까지 옮겨도 차이 남음)' : ''}`}</small></td></tr>`).join(''))}
          <p class="shipping-note">${escapeHtml(mix.size_calibration?.note_ko || '')} 1회 적재량 = 1년간 그 항구 벌크선(또는 탱커) 수출입 추정 톤 ÷ 기항 수. PortWatch는 AIS의 선박 DWT와 흘수로 적재량을 추정합니다. 항구 전체 평균이라 목적지별 차이(예: 일본행 파나막스·인도행 케이프)는 대표 선형 배정이 맡고, 보정은 그 항구의 모든 국가 쌍에 같은 비율로 들어갑니다.</p>`,
          badge('관측 보정', 'observed', `IMF PortWatch 항구 일일 자료 · ${escapeHtml(mix.size_calibration?.since || '')}부터 1년`));
      };

      const rulesPanel = () => panel('ASSUMPTIONS', '바다로 가지 않는 몫, 항구 한계, 제외한 신고', `
        ${table(['구간', '화물', { label: '해상 몫', align: 'right' }, '이유'],
          asArray(mix.sea_rules).map(r => `<tr><td>${escapeHtml(name(r.a))} ${r.both_ways ? '↔' : '→'} ${escapeHtml(name(r.b))}</td><td><small>${r.segments ? r.segments.map(id => escapeHtml(segOf(id)?.name_ko || id)).join(', ') : '전체'}</small></td>
            <td style="text-align:right">${formatPct(r.share * 100, 0)}</td><td><small>${escapeHtml(r.note_ko || '')}</small></td></tr>`).join(''))}
        <p class="shipping-note"><strong>항구 크기 한계:</strong> ${asArray(lanes.ports).filter(p => p.class_caps).map(p => `${escapeHtml(portName(p.id))} — ${Object.entries(p.class_caps).map(([s, c]) => `${escapeHtml(segOf(s)?.name_ko || s)} ${escapeHtml(clsOf(c)?.class_ko || c)}까지`).join(', ')} (${escapeHtml(p.class_caps_ko || '')})`).join(' · ')}</p>
        ${asArray(mix.excluded).map(e => `<p class="shipping-note"><strong>제외:</strong> ${escapeHtml(e.note_ko)}</p>`).join('')}
        ${asArray(mix.prefer_importer).map(e => `<p class="shipping-note"><strong>수입국 신고 우선:</strong> ${escapeHtml(e.note_ko)}</p>`).join('')}
        ${countries.filter(c => c.note_ko).map(c => `<p class="shipping-note"><strong>${escapeHtml(c.name_ko)} 항구:</strong> ${escapeHtml(c.note_ko)}</p>`).join('')}
        ${asArray(mix.weight_repairs).length ? `<p class="shipping-note"><strong>무게를 고쳐 쓴 신고:</strong> ${[...asArray(mix.weight_repairs)].filter(r => r.year === asArray(mix.years).slice().sort().pop()).sort((x, y) => y.declared_t - x.declared_t).slice(0, 5).map(r => { const who = iso3 => escapeHtml(name(iso3)); return `${who(r.reporter)}의 ${who(r.partner)} ${r.flow === 'M' ? '수입' : '수출'} ${escapeHtml(segOf(r.segment)?.name_ko || '')} ${formatMt(r.declared_t)} → ${formatMt(r.used_t)}`; }).join(' · ')}. 톤당 값이 그해 중간값의 5분의 1도 안 되는 원유·제품·가스 신고는 단위 오류로 보고 금액으로 무게를 다시 계산했습니다.</p>` : ''}
        ${asArray(mix.hidden_exports).length ? `<p class="shipping-note"><strong>상대국을 숨긴 수출 (따로 세고 미러로 채움):</strong> ${asArray(mix.hidden_exports).slice(0, 6).map(h => `${escapeHtml(name(h.reporter))} ${escapeHtml(segOf(h.segment)?.name_ko || '')} ${formatMt(h.t)}`).join(' · ')}</p>` : ''}`,
        badge('가정', 'neutral', '운송수단 신고가 없어 규칙으로 처리'));

      // ---- interaction
      const bindPan = mapEl => bindMapView(mapEl, view, { getLon0: () => lon0, setLon0: v => { lon0 = v; }, redraw: () => drawMap() });
      const resetView = () => { view.k = 1; view.ty = 0; };
      const pickLane = key => {
        if (origin === ALL) selLane = key; else dest = key;
        draw();
        mount.querySelector('.flow-voyage')?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' });
      };
      const chooseCountry = iso3 => { if (iso3 !== ALL && !selectable.has(iso3)) return; origin = iso3; if (iso3 !== ALL) openGroup = countries.find(c => c.iso3 === iso3)?.group || openGroup; pick = null; dest = null;
        direction = 'both';
        draw(); };
      // Turn the map so the selected flows sit in the middle (tonnage-weighted
      // circular mean of their port longitudes); the default world view stays put.
      let centredFor = null;
      const autoCenter = segments => {
        const key = `${origin}|${pick}|${baltic}|${tc}`;
        if (key === centredFor) return;
        centredFor = key;
        resetView();
        if (origin === ALL && !pick && !baltic && !tc) { lon0 = GMAP.lon0; return; }
        let sx = 0, sy = 0;
        segments.forEach(sg => [sg.lane.a, sg.lane.b].forEach(id => {
          const p = ports.get(id);
          if (!p) return;
          const r = p.coordinates[0] * Math.PI / 180;
          sx += Math.cos(r) * sg.t; sy += Math.sin(r) * sg.t;
        }));
        if (!sx && !sy) return;
        lon0 = gfWrap(Math.atan2(sy, sx) * 180 / Math.PI - 180, -180);
      };
      const drawMap = () => {
        const el = mount.querySelector('[data-bflow-map]');
        if (!el) return;
        const segments = risk.only() ? [] : segmentsFor();
        if (!risk.only()) autoCenter(segments);
        gfView = view;
        el.innerHTML = risk.only() ? risk.onlyMap(geo, lon0, lanes.corridors) : mapSvg(segments);
        gfView = GF_FULL;
        el.querySelectorAll('[data-bflow-country]').forEach(x => x.addEventListener('click', () => chooseCountry(x.dataset.bflowCountry)));
        el.querySelectorAll('[data-bflow-pick]').forEach(x => x.addEventListener('click', () => pickLane(x.dataset.bflowPick)));
        el.querySelectorAll('[data-bflow-color]').forEach(x => x.addEventListener('click', () => { colorBy = x.dataset.bflowColor; drawMap(); }));
        bindPan(el);
        risk.bind(el, {
          frame: () => ({ lon0, k: view.k, ty: view.ty }), picksCountry: false, redraw: drawMap,
          redrawAll: () => { draw(); return mount.querySelector('[data-gflow-insonly]'); },
          save: () => ({ lon0, ...view }), restore: x => { lon0 = x.lon0; view.k = x.k; view.ty = x.ty; }
        });
      };
      // ---- 한국 석탄: 적재항 × 하역항
      const krShown = () => !!krCoal && origin === 'KOR' && direction !== 'out' && cls === 'all' && segsNow().includes('coal');
      const krRows = () => {
        const byKey = new Map(asArray(krCoal.lanes).map(l => [l.key, { ...l, sea: 'kr_coal' }]));
        return krCoal.origins.flatMap(o => o.ports.flatMap(p => {
          const direct = byKey.get(`${p.id}|${krTo}`);
          const round = p.alt_class && byKey.get(`${p.id}|${krTo}#panama+suez`);
          return [{ o, p, lane: direct, cls: p.class }].concat(round ? [{ o, p, lane: round, cls: p.alt_class, alt: true }] : []);
        })).filter(x => x.lane).map(x => ({ ...x, id: x.lane.key.replace(`|${krTo}`, '') }));
      };
      const krKn = c => clsOf(c)?.speed_kn || 12.5;
      const krDays = (x, month) => usualDays(x.lane.distance_nm, krKn(x.cls), x.lane, x.cls, month, month === undefined ? x.lane.a : undefined);
      const krPanel = () => {
        if (!krShown()) return '';
        const [y0, y1] = krCoal.years;
        const rows = krRows();
        const pick = rows.find(x => x.id === krFrom) || rows[0];
        const to = krCoal.discharge.find(d => d.id === krTo);
        const total = krCoal.total_t[y0];
        const port = mix.port_days_per_round_trip || 5;
        const body = krCoal.origins.map(o => {
          const list = rows.filter(x => x.o === o);
          const t = o.import_t[y0], prev = o.import_t[y1];
          return list.map((x, i) => {
            const months = seaState ? Array.from({ length: 12 }, (_, m) => krDays(x, m + 1)) : [krDays(x)];
            const [lo, hi] = [Math.min(...months), Math.max(...months)];
            return `<tr data-bflow-kr-from="${escapeHtml(x.id)}" style="cursor:pointer"${x === pick ? ' class="is-selected"' : ''}>
              ${i ? '' : `<td rowspan="${list.length}" style="vertical-align:top"><i class="mix-dot" style="background:${o.color}"></i><strong style="color:#f1f5f9">${escapeHtml(o.name_ko)}</strong><br><small>${formatMt(t)} · ${formatPct(t / total * 100, 1)}${prev ? `<br>${y1}년보다 ${t >= prev ? '+' : '−'}${formatPct(Math.abs(t / prev - 1) * 100, 0)}` : ''}</small></td>`}
              <td style="font-weight:500;color:#f1f5f9">${escapeHtml(x.p.name_ko)}${x.alt ? '<br><small style="color:#94a3b8">희망봉 경유</small>' : x.lane.corridors.includes('panama') ? '<br><small style="color:#94a3b8">파나마 경유</small>' : ''}</td>
              <td><small><i class="mix-dot" style="background:${clsOf(x.cls)?.color}"></i>${escapeHtml(clsOf(x.cls)?.class_ko || x.cls)}${x.p.observed && !x.alt ? `<br>관측 기항당 ${formatMt(x.p.observed.t_per_call)}` : ''}</small></td>
              <td style="text-align:right">${formatNumber(x.lane.distance_nm)}nm</td>
              <td style="text-align:right;font-weight:600">약 ${formatNumber(krDays(x), 1)}일</td>
              <td style="text-align:right"><small>${hi - lo < 0.1 ? '거의 같음' : `${formatNumber(lo, 1)}~${formatNumber(hi, 1)}일`}</small></td>
              <td style="text-align:right">약 ${dayText(voyageCycle(x.lane.distance_nm, krKn(x.cls), port, x.lane, x.cls))}일</td></tr>`;
          }).join('');
        }).join('');
        return panel('COAL INTO KOREA', `한국 석탄 — 어느 항구에서 며칠 걸리나 (${to.name_ko} 하역)`, `
          <div class="shipping-observed-type-controls shipping-sim-row gflow-picks" role="group" aria-label="하역항"><small style="color:#94a3b8;min-width:52px">하역항</small>
            ${krCoal.discharge.map(d => `<button type="button" data-bflow-kr-to="${escapeHtml(d.id)}" aria-pressed="${d.id === krTo}" title="${escapeHtml(d.note_ko)}">${escapeHtml(d.name_ko)}</button>`).join('')}</div>
          <div data-bflow-kr-map></div>
          <div class="flow-voyage"><h3 class="mix-pair-title">${escapeHtml(pick.p.name_ko)} → ${escapeHtml(to.name_ko)} — ${formatNumber(pick.lane.distance_nm)}nm · ${periodText()} 출항 약 ${formatNumber(krDays(pick), 1)}일</h3>
            ${monthStrip(pick.lane.distance_nm, krKn(pick.cls), pick.lane, pick.cls, pick.lane.a)}</div>
          ${table([`나라 (${y0}년 수입)`, '적재항', '주 선형', { label: '거리', align: 'right' }, { label: `통상 편도 (${periodText()})`, align: 'right' }, { label: '열두 달 범위', align: 'right' }, { label: '왕복 1항차', align: 'right' }], body)}
          <p class="shipping-note">수입량은 한국이 신고한 HS 2701(무연탄·유연탄) 순중량입니다: ${y0}년 ${formatMt(total)}, 표의 9개국이 ${formatPct((1 - krCoal.other_t[y0] / total) * 100, 1)}. <strong>어느 적재항에서 얼마가 한국으로 왔는지는 무료 공개 자료에 없어</strong> 나라 합계만 적고, 항구는 그 나라의 주요 석탄 수출항을 모두 보여 줍니다. 관측 기항당 적재량(PortWatch 최근 1년)은 석탄이 아닌 건화물과 다른 나라로 가는 배도 섞인 평균입니다. 콜롬비아·미국 동안은 파나막스면 파나마 운하, 케이프면 희망봉으로 돕니다. 선적 대기는 넣지 않았습니다.</p>`,
          badge('공식 통계 + 계산', 'estimated', `UN Comtrade ${y0} · searoute · NOAA 파고`));
      };
      const krMapSvg = () => {
        const rows = krRows();
        const pick = rows.find(x => x.id === krFrom) || rows[0];
        const to = krCoal.discharge.find(d => d.id === krTo);
        const max = Math.max(...krCoal.origins.map(o => o.import_t[krCoal.years[0]]));
        const placed = [];
        const at = c => [gfX(gfWrap(c[0], krLon0), krLon0), gfY(c[1])];
        const lines = [...rows].sort((a, b) => (a === pick) - (b === pick)).map(x => GF_COPIES.map(dx =>
          `<path d="${gflowPath([...x.lane.path].reverse(), dx, krLon0)}" fill="none" stroke="${x.o.color}" stroke-width="${(1 + 4 * Math.sqrt(x.o.import_t[krCoal.years[0]] / max) * (x === pick ? 1 : 0.55)).toFixed(1)}" stroke-linecap="round" stroke-linejoin="round" opacity="${x === pick ? 1 : 0.6}"${x.alt ? ' stroke-dasharray="5 4"' : ''} data-bflow-kr-from="${escapeHtml(x.id)}" style="cursor:pointer"><title>${escapeHtml(`${x.o.name_ko} ${x.p.name_ko} → ${to.name_ko} · ${formatNumber(x.lane.distance_nm)}nm · 약 ${preciseDays(krDays(x))}일`)}</title></path>`).join('')).join('');
        const dots = [...rows].filter(x => !x.alt).sort((a, b) => (b === pick) - (a === pick) || b.o.import_t[krCoal.years[0]] - a.o.import_t[krCoal.years[0]]).map(x => {
          const [cx, cy] = at(x.p.coordinates);
          const text = `${x.p.name_ko.split(/[ ·]/)[0]} ${preciseDays(krDays(x))}일`;
          const w = text.length * 7 + 8;
          const spot = [[8, 4], [8, -8], [8, 16], [-w, 4], [-w, -8]].map(([dx, dy]) => ({ x: cx + dx, y: cy + dy - 11, w, h: 14 }))
            .find(q => q.x > 2 && q.x + w < GMAP.W - 2 && !placed.some(o => q.x < o.x + o.w && q.x + q.w > o.x && q.y < o.y + o.h && q.y + q.h > o.y));
          if (spot) placed.push(spot);
          return `<g data-bflow-kr-from="${escapeHtml(x.id)}" style="cursor:pointer"><circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${x === pick ? 4.5 : 3}" fill="${x.o.color}" stroke="#0b1220" />${spot ? `<text x="${spot.x.toFixed(1)}" y="${(spot.y + 11).toFixed(1)}" class="mix-port-label${x === pick ? ' is-active' : ''}">${escapeHtml(text)}</text>` : ''}<title>${escapeHtml(`${x.o.name_ko} ${x.p.name_ko}`)}</title></g>`;
        }).join('');
        const [kx, ky] = at(to.coordinates);
        return `<div class="cascade-map-wrap"><svg viewBox="0 0 ${GMAP.W} ${GMAP.H}" class="cascade-map-svg gflow-map-svg" role="img" aria-label="한국 석탄 적재항과 바닷길">
            <rect width="${GMAP.W}" height="${GMAP.H}" fill="#0b1220" />
            <g data-gflow-pan>${gflowLand(geo, new Set(), 'KOR', krLon0)}${lines}${dots}<circle cx="${kx.toFixed(1)}" cy="${ky.toFixed(1)}" r="5" fill="#f1f5f9" stroke="#0b1220" /></g>
          </svg></div>
          <div class="mix-legend">${krCoal.origins.map(o => `<span><i style="background:${o.color}"></i>${escapeHtml(o.name_ko)}</span>`).join('')}<span>숫자 = ${periodText()} 출항 통상 편도</span><span>점선 = 케이프선이 희망봉으로 도는 길</span></div>`;
      };
      // ---- 철광석·석탄·곡물·보크사이트·원유·석유제품: 적재항 × 하역항 (나라 물동량을 항만 비율로 나눈 추정)
      const orePairs = () => {
        if (origin === ALL && !byPort()) return [];
        const ids = segsNow().filter(id => splitSegs.has(id));
        // Korea's coal has its own port table below.
        return sets.pairs.filter(p => p.split && ids.includes(p.segment) && !(krShown() && p.segment === 'coal') && (origin === ALL || inDirection(p, origin, direction))).sort((a, b) => b.sea_t - a.sea_t);
      };
      const orePanel = () => {
        const list = orePairs();
        if (!list.length) return '';
        const idOf = p => `${p.segment}|${p.origin}|${p.destination}`;
        const many = new Set(list.map(p => p.segment)).size > 1;
        const pair = list.find(p => idOf(p) === orePair) || (origin !== ALL && list.find(p => flowKey(p, origin) === dest)) || list[0];
        const cells = new Map();
        pair.mix.forEach(m => {
          const k = `${m.from_port}|${m.to_port}`;
          const x = cells.get(k) || { k, from: m.from_port, to: m.to_port, t: 0, voyages: 0, ships: 0, parts: [] };
          x.t += m.sea_t; x.voyages += m.voyages; x.ships += m.ships; x.parts.push(m);
          cells.set(k, x);
        });
        cells.forEach(x => { x.parts.sort((a, b) => b.sea_t - a.sea_t); x.m = x.parts[0]; x.lane = laneByKey.get(x.m.lane); });
        const sumPort = key => [...cells.values()].reduce((acc, x) => { acc[x[key]] = (acc[x[key]] || 0) + x.t; return acc; }, {});
        const [fromT, toT] = [sumPort('from'), sumPort('to')];
        const order = o => Object.keys(o).sort((a, b) => o[b] - o[a]);
        const [froms, tos] = [order(fromT), order(toT)];
        const cell = cells.get(oreCell) || cells.get(`${froms[0]}|${tos[0]}`);
        const short = id => ports.get(id)?.port_ko || id;
        const kn = c => clsOf(c)?.speed_kn || 12.5;
        const days = x => sailDays(x.lane, x.m.class, x.from);
        const port = mix.port_days_per_round_trip || 5;
        const ptc = t => formatPct(t / pair.sea_t * 100, 0);
        // What PortWatch saw the whole port handle: the ceiling our estimate has to fit under.
        const shipKind = clsOf(pair.class)?.family === 'dry' ? 'dry_bulk' : 'tanker';
        const seen = (id, flow) => { const k = `${shipKind}_${flow}`; const v = monthOn() ? monthly.ports?.[id]?.[k]?.[months.indexOf(volMonth)] : mix.port_observed?.ports?.[id]?.[k]; return v >= (monthOn() ? 0.1 : 1) ? `관측 ${formatMt(v * 1e6)}` : ''; };
        const heads = ['하역항 \\ 적재항'].concat(froms.map(id => ({ label: `${short(id)} · ${ptc(fromT[id])}${seen(id, 'export') ? ` · ${seen(id, 'export')}` : ''}`, align: 'right' })));
        const body = tos.map(b => `<tr><td style="font-weight:500;color:#f1f5f9;position:sticky;left:0;z-index:1;background:#0f172a;min-width:92px">${escapeHtml(short(b))}<br><small style="color:#94a3b8">${formatMt(toT[b])} · ${ptc(toT[b])}${seen(b, 'import') ? `<br>${seen(b, 'import')}` : ''}</small></td>${froms.map(a => {
          const x = cells.get(`${a}|${b}`);
          return x ? `<td data-bflow-ore-cell="${escapeHtml(x.k)}" role="button" tabindex="0" aria-pressed="${x === cell}" style="text-align:right;white-space:nowrap;cursor:pointer${x === cell ? ';outline:1.5px solid #38bdf8;outline-offset:-2px' : ''}"><strong>${formatNumber(days(x), 1)}일</strong><br><small>${formatNumber(x.lane.distance_nm)}nm<br>왕복 ${formatNumber(voyageCycle(x.lane.distance_nm, kn(x.m.class), port, x.lane, x.m.class), 0)}일 · ${formatMt(x.t)}</small></td>` : '<td style="text-align:right">—</td>';
        }).join('')}</tr>`).join('');
        const groupOf = iso3 => countries.find(c => c.iso3 === iso3)?.group;
        // Harvest months of the exporter's crop: when its ports are busiest.
        const harvest = asArray(asArray(mix.harvests).find(h => h.segment === pair.segment && h.country === pair.origin)?.windows);
        const md = v => { const [m, d] = v.split('-').map(Number); return `${m}월 ${d}일`; };
        const inHarvest = m => harvest.some(w => { const [a, b] = [Number(w.start.slice(0, 2)), Number(w.end.slice(0, 2))]; return a <= b ? m >= a && m <= b : m >= a || m <= b; });
        const harvestLine = !harvest.length ? '' : `<p class="shipping-note" style="margin-bottom:4px"><strong>${escapeHtml(name(pair.origin))} ${escapeHtml(segOf(pair.segment)?.name_ko || '')} 수확철</strong></p>
          <div class="bflow-harvest" role="img" aria-label="수확하는 달: ${Array.from({ length: 12 }, (_, i) => i + 1).filter(inHarvest).join(', ')}월" style="display:grid;grid-template-columns:repeat(12,1fr);gap:2px">${Array.from({ length: 12 }, (_, i) => `<span style="text-align:center;font-size:11px;padding:4px 0;border-radius:3px;${inHarvest(i + 1) ? `background:${segOf(pair.segment)?.color};color:#0b1220;font-weight:600` : 'background:#1e293b;color:#94a3b8'}">${i + 1}<span aria-hidden="true">월</span></span>`).join('')}</div>
          <p class="shipping-note">${harvest.map(w => `${escapeHtml(w.area_ko)} ${md(w.start)}~${md(w.end)}`).join(' / ')}. 평년 일정이며, 수출은 보통 수확이 시작된 뒤 몇 달에 몰립니다. ${monthly ? '달마다 얼마나 다른지는 위 월별 그래프에 나옵니다.' : '아래 물동량과 항차는 연간 값이라 달마다 다릅니다.'}</p>`;
        // The terminals behind each port (coal, LNG), with design capacity.
        const terminalList = ids => ids.map(id => ({ id, list: asArray(mix.terminals?.[pair.segment]?.[id]) })).filter(x => x.list.length)
          .map(x => `<li><strong>${escapeHtml(short(x.id))}</strong> ${x.list.slice(0, 8).map(t => `${escapeHtml(t.name)}${t.mt ? ` <small>${formatNumber(t.mt, t.mt < 10 ? 1 : 0)}</small>` : ''}`).join(' · ')}${x.list.length > 8 ? ` 외 ${formatNumber(x.list.length - 8)}곳` : ''}</li>`).join('');
        const [loadTerms, dischargeTerms] = [terminalList(froms), terminalList(tos)];
        const terminalBlock = !(loadTerms || dischargeTerms) ? '' : `<details class="gflow-more" open><summary>항구별 터미널 (숫자 = 연간 설비 용량, 백만t)</summary>
            ${loadTerms ? `<p class="shipping-note" style="margin-bottom:0"><strong>싣는 곳</strong></p><ul class="shipping-note bflow-terminals">${loadTerms}</ul>` : ''}${dischargeTerms ? `<p class="shipping-note" style="margin-bottom:0"><strong>내리는 곳</strong></p><ul class="shipping-note bflow-terminals">${dischargeTerms}</ul>` : ''}
            <p class="shipping-note">Global Energy Monitor 터미널 목록(석탄 2024년 12월판, LNG 2026년 10월판)에서 가동 중인 곳입니다. 설비 용량이지 실제 처리량이 아닙니다. 숫자가 없는 곳은 용량 자료가 없거나 값이 이상해 뺀 것입니다.</p></details>`;
        const basis = [['export', pair.origin, pair.destination], ['import', pair.destination, pair.origin]].map(([role, me, other]) =>
          asArray(mix.port_splits).find(x => x.segment === pair.segment && x.role === role && x.country === me && (!x.partners || x.partners.includes(other) || x.partners.includes(groupOf(other))))).filter(Boolean);
        return panel('PORT TO PORT', `${segOf(pair.segment)?.name_ko || ''} — 어느 항구에서 어느 항구로, 며칠`, `
          ${row('나라 쌍', list.slice(0, 12).map(p => btn('bflow-ore-pair', idOf(p), p === pair, `${many ? `${segOf(p.segment)?.name_ko} ` : ''}${name(p.origin)} → ${name(p.destination)} ${formatMt(p.sea_t)}`)).join(''))}
          ${harvestLine}
          <div class="flow-voyage"><h3 class="mix-pair-title">${escapeHtml(short(cell.from))} → ${escapeHtml(short(cell.to))}</h3>
            <div class="shipping-kpi-grid mix-pair-kpis">
              ${kpi('거리 (편도)', `${formatNumber(cell.lane.distance_nm)}nm`, asArray(cell.lane.corridors).map(corridorName).join(' · ') || '열린 바다')}
              ${kpi(`통상 편도 (${periodText()} 출항)`, `약 ${formatNumber(days(cell), 1)}일`, `${clsOf(cell.m.class)?.class_ko || ''} ${formatNumber(kn(cell.m.class), 1)}노트`)}
              ${kpi('왕복 1항차', `약 ${formatNumber(voyageCycle(cell.lane.distance_nm, kn(cell.m.class), port, cell.lane, cell.m.class), 0)}일`, `하역 ${formatNumber(port, 0)}일 포함 · 대기 제외`)}
              ${kpi(`물동량 (${unit()}, 추정)`, formatMt(cell.t), cell.parts.map(m => `${clsOf(m.class)?.class_ko || m.class} ${formatPct(m.sea_t / cell.t * 100, 0)}`).join(' · '))}
              ${kpi(`항차 (${unit()}, 추정)`, `약 ${formatNumber(cell.voyages, cell.voyages < 10 ? 1 : 0)}항차`, gapText(cell.voyages))}
            </div>${monthStrip(cell.lane.distance_nm, kn(cell.m.class), cell.lane, cell.m.class, cell.from)}</div>
          ${table(heads, body)}
          ${terminalBlock}
          <p class="shipping-note">칸을 누르면 그 구간이 위에 나옵니다. 굵은 숫자는 ${periodText()} 출항 통상 편도 기간입니다. <strong>물동량은 추정치입니다.</strong> ${escapeHtml(mix.port_splits_note_ko || '')} ${monthOn() ? `항구 비율은 연간 값을 ${unit()} 물동량에 그대로 적용했습니다. ` : ''}'관측'은 그 항만 일대가 ${monthOn() ? unit() : '최근 1년'} 동안 다룬 ${shipKind === 'dry_bulk' ? '건화물' : '탱커·가스선 화물'} 전체(모든 나라·모든 화물, 자국 연안 운송 포함)로, IMF PortWatch가 선박 흘수로 추정한 값입니다. 대형 유조선과 해상 부두는 실제보다 적게 잡힙니다.</p>
          ${basis.map(x => `<p class="shipping-note"><strong>${escapeHtml(name(x.country))} ${x.role === 'export' ? '적재항' : '하역항'} 비율:</strong> ${escapeHtml(x.basis_ko)}</p>`).join('')}`,
          badge('공식 통계 + 추정 배분', 'estimated', 'UN Comtrade · PortWatch · searoute · NOAA 파고'));
      };
      const pickKr = id => { krFrom = id; draw(); };
      const drawKrMap = () => {
        const el = mount.querySelector('[data-bflow-kr-map]');
        if (!el) return;
        gfView = krView;
        el.innerHTML = krMapSvg();
        gfView = GF_FULL;
        el.querySelectorAll('[data-bflow-kr-from]').forEach(x => x.addEventListener('click', () => pickKr(x.dataset.bflowKrFrom)));
        bindMapView(el, krView, { getLon0: () => krLon0, setLon0: v => { krLon0 = v; }, redraw: () => drawKrMap() });
      };
      const btn = (attr, value, on, label, color, empty = false) => `<button type="button" data-${attr}="${escapeHtml(value)}" aria-pressed="${on}"${empty ? ' class="is-empty" title="지금 고른 다른 조건에서는 이 흐름이 없습니다"' : ''}>${color ? `<i class="mix-dot" style="background:${color}"></i>` : ''}${escapeHtml(label)}</button>`;
      const none = over => tonnesWith(over) <= 0;
      const krButton = () => `<button type="button" data-bflow-krcoal aria-pressed="${krShown() && cargo === 'coal'}">한국행 석탄 (항구별)</button>`;
      // 구조적으로 있는지(나라·항로 선택과 무관하게 이 선종·화물·크기 조합에 흐름이 있는지).
      // 없는 선택지는 흐리게가 아니라 아예 숨긴다 — 선종 → 화물 → 크기 → 항로 순으로 좁혀진다.
      const exists = over => tonnesWith({ origin: ALL, pick: null, baltic: null, tc: null, ...over }) > 0;
      const tcShown = () => tcRoutes.filter(r => {
        const c = tcBaskets.find(x => x.id === r.basket)?.class;
        return (cls === 'all' || c === cls) && exists({ tc: r.id });
      });
      const classesShown = () => classesNow().filter(c => exists({ cls: c.id }));
      const routesShown = () => routes.filter(r => asArray(r.segments).some(id => segsNow().includes(id)) && exists({ baltic: r.id }))
        .sort((a, b) => (b.code ? 1 : 0) - (a.code ? 1 : 0));
      const row = (label, html) => `<div class="shipping-observed-type-controls shipping-sim-row gflow-picks" role="group" aria-label="${escapeHtml(label)}"><small style="color:#94a3b8;min-width:52px">${escapeHtml(label)}</small>${html}</div>`;

      // ---- coal by kind: the picker and what each pair is made of
      const kindRow = () => !coalKinds || cargo !== 'coal' || type !== 'dry_bulk' ? '' : row('석탄 종류', [btn('bflow-kind', 'all', kind === 'all', '전체')]
        .concat(coalKinds.list.map(k => btn('bflow-kind', k.id, kind === k.id, k.name_ko))).join(''))
        + (kindOn() && !monthRows().length ? `<div class="shipping-callout"><strong>이 조건에는 ${escapeHtml(kindName(kind))}으로 신고된 물동량이 없습니다.</strong> <button type="button" class="shipping-link-button" data-bflow-kind="all">석탄 전체로 보기</button></div>` : '');
      const kindPanel = () => {
        if (!coalKinds || segsNow().length !== 1 || segsNow()[0] !== 'coal') return '';
        const i = monthOn() ? months.indexOf(volMonth) : null;
        const total = p => i === null ? p.t : monthly.pairs?.[pairKey(p)]?.[i] ?? null;
        const parts = p => coalKinds.list.map(k => i === null ? (coalKinds.annual[pairKey(p)] ? kindYear(p, k.id) : null) : kindMonth(p, k.id, i));
        const all = annual.pairs.filter(inView).map(p => ({ p, t: total(p), v: parts(p) })).filter(x => x.t > 0).sort((a, b) => b.t - a.t);
        if (!all.length) return '';
        const sumT = all.reduce((n, x) => n + x.t, 0);
        const sums = coalKinds.list.map((k, n) => all.reduce((a, x) => a + (x.v[n] || 0), 0));
        const rest = sumT - sums.reduce((a, b) => a + b, 0);
        const cell = (v, t) => `<td style="text-align:right">${v === null ? '—' : v > 0 ? `${v < 1000 ? '1천t 미만' : formatMt(v)}<br><small>${v / t < 0.01 ? '1% 미만' : formatPct(v / t * 100, 0)}</small>` : '0'}</td>`;
        const other = p => coalKinds.other_report[pairKey(p)];
        const lent = p => asArray(coalKinds.exporter_split).includes(pairKey(p));
        const line = p => coalKinds.list.map((k, n) => ({ k, v: other(p)[n] })).filter(x => x.v >= 0.01).sort((a, b) => b.v - a.v).map(x => `${escapeHtml(x.k.name_ko)} ${formatPct(x.v * 100, 0)}`).join(' · ');
        return panel('COAL BY KIND', `석탄 종류별 — ${origin === ALL ? '큰 국가 쌍' : escapeHtml(name(origin))} (${unit()})`, `
          <div class="shipping-kpi-grid mix-pair-kpis">${coalKinds.list.map((k, n) => kpi(`${k.name_ko} (${unit()})`, sums[n] > 0 ? formatMt(sums[n]) : '없음', formatPct(sums[n] / sumT * 100, 1))).join('')}${rest / sumT >= 0.005 ? kpi(`구분 없음 (${unit()})`, formatMt(rest), formatPct(rest / sumT * 100, 1)) : ''}</div>
          ${table(['국가 쌍', { label: '석탄 합계', align: 'right' }].concat(coalKinds.list.map(k => ({ label: k.name_ko, align: 'right' })), ['상대국 신고가 다른 경우']), all.slice(0, 20).map(({ p, t, v }) => `<tr><td style="font-weight:500;color:#f1f5f9">${escapeHtml(name(p.origin))} → ${escapeHtml(name(p.destination))}<br><small style="color:#94a3b8">${escapeHtml(name(p.basis === 'mirror_imports' ? p.destination : p.origin))} 신고 기준${lent(p) ? ` · 종류는 ${escapeHtml(name(p.origin))} 신고` : ''}</small></td><td style="text-align:right;font-weight:600">${formatMt(t)}</td>${v.map(x => cell(x, t)).join('')}<td><small>${other(p) ? `<span style="color:#fbbf24">분류 다름</span> — ${escapeHtml(name(p.basis === 'mirror_imports' && !lent(p) ? p.origin : p.destination))} 신고로는 ${line(p)}` : ''}</small></td></tr>`).join(''))}
          <p class="shipping-note">${all.length > 20 ? `물동량 상위 20개 · 전체 ${formatNumber(all.length)}개. ` : ''}무연탄은 HS 2701.11, 유연탄은 2701.12, 기타 석탄(아역청탄 등)은 2701.19입니다. <strong>유연탄에는 제철용 원료탄과 발전용 연료탄이 함께 들어 있습니다.</strong> 전 세계 공통 품목 번호로는 둘을 나눌 수 없고, 발열량·유황·회분도 무역 통계에 없습니다. 특히 저열량탄은 나라에 따라 유연탄이나 기타 석탄으로 다르게 신고합니다. <strong>인도는 제철용 석탄까지 거의 모두 기타 석탄으로 신고</strong>하므로, 인도행은 수출국 신고의 종류 비율을 씁니다. 러시아처럼 신고가 없는 수출국은 인도 신고를 그대로 써 유연탄이 기타 석탄으로 잡힙니다.</p>
          <p class="shipping-note">'구분 없음'은 조개탄, 무게를 적지 않은 신고, 종류를 알 수 없는 물량입니다. 두 나라 분류가 다르면 한쪽 신고만 쓰고, 그 나라 신고가 없는 달은 '—'로 비워 둡니다. 종류를 골라도 항구 비율과 배 크기는 석탄 전체의 값을 그대로 씁니다.</p>`,
          badge('공식 통계', 'observed', 'UN Comtrade HS 6단위'));
      };

      // ---- months: the picker, what is missing, and the bars
      const inView = p => p.mix && segsNow().includes(p.segment) && (origin === ALL || inDirection(p, origin, direction));
      const monthRows = () => annual.pairs.filter(p => inView(p) && yearOf(p) > 0);
      const coverageOf = (list, i) => { let have = 0, all = 0; list.forEach(p => { all += yearOf(p); if (monthOf(p, i) !== null) have += yearOf(p); }); return all ? have / all : 0; };
      const monthsReady = () => monthly && segsNow().every(id => monthlySegs.has(id));
      // The months worth offering: at least half of the year's trade in view has been filed.
      const offered = () => { const list = monthRows(); return months.filter((m, i) => coverageOf(list, i) >= 0.5); };
      const pickVolume = m => {
        volMonth = m;
        if (m) { flowMonth = Number(m.slice(5)); flowWeek = false; }
        draw();
      };
      const volumeRow = () => {
        if (!monthly) return '';
        if (!monthsReady()) return `<p class="shipping-note" style="margin:4px 0">${[...monthlySegs].map(id => escapeHtml(segOf(id)?.name_ko || id)).join('·')} 중 하나를 고르면 <strong>월별 물동량</strong>을 볼 수 있습니다.</p>`;
        const list = offered();
        if (!list.length) return '<p class="shipping-note" style="margin:4px 0"><strong>월별 자료 없음</strong> — 이 조건의 나라들은 월별 통계를 내지 않거나 아직 신고하지 않았습니다. 연간 물동량을 보여 줍니다.</p>';
        if (volMonth && !list.includes(volMonth)) list.push(volMonth);
        return `<div class="shipping-sim-row"><label>물동량 기간 <select class="shipping-select" data-bflow-vol-select><option value="">연간</option>${list.sort().reverse().map(m => `<option value="${m}"${m === volMonth ? ' selected' : ''}>${monthName(m)}</option>`).join('')}</select></label>
          ${volMonth ? '<button type="button" class="shipping-link-button" data-bflow-vol="">연간으로 돌아가기</button>' : '<small style="color:#94a3b8">달을 고르면 지도·표의 물동량과 출항 시기가 함께 바뀝니다.</small>'}</div>`;
      };
      const monthGaps = () => {
        if (!monthOn()) return '';
        const i = months.indexOf(volMonth), list = monthRows();
        const gone = list.filter(p => monthOf(p, i) === null).sort((a, b) => yearOf(b) - yearOf(a));
        const some = list.some(p => monthOf(p, i) > 0);
        const share = 1 - coverageOf(list, i);
        return `${some ? '' : `<div class="shipping-callout"><strong>${unit()}에는 이 조건의 물동량이 없거나 자료가 없습니다.</strong> <button type="button" class="shipping-link-button" data-bflow-vol="">연간으로 보기</button></div>`}
          ${gone.length ? `<p class="shipping-note" style="margin:4px 0"><strong>${unit()} 자료 없음:</strong> 국가 쌍 ${formatNumber(gone.length)}개(연간 물동량의 ${share < 0.01 ? '1% 미만' : `약 ${formatPct(share * 100, 0)}`}) — ${gone.slice(0, 5).map(p => `${escapeHtml(name(p.origin))}→${escapeHtml(name(p.destination))}`).join(', ')}${gone.length > 5 ? ' 등' : ''}. 지도와 합계에서 뺐습니다.</p>` : ''}`;
      };
      // Bars for one set of pairs. A month with part of the trade unfiled is drawn hollow: its total is too low, not a dip.
      const FULL = 0.9;
      const monthBars = (title, list, end) => {
        const cells = months.map((m, i) => ({ m, i, cover: coverageOf(list, i), t: list.reduce((s, p) => s + (monthOf(p, i) || 0), 0) })).slice(Math.max(0, end - 24), end);
        if (!cells.some(c => c.t > 0)) return `<p class="shipping-note"><strong>${escapeHtml(title)}:</strong> 월별 자료 없음</p>`;
        const max = Math.max(...cells.map(c => c.t));
        const full = cells.filter(c => c.cover >= FULL);
        // The chosen month, or the latest complete one; if that is long ago, the latest with half the trade filed, and say so.
        const lastFull = full[full.length - 1], half = cells.filter(c => c.cover >= 0.5).pop();
        const now = cells.find(c => c.m === monthOn()) || (lastFull && lastFull.i >= cells[cells.length - 1].i - 9 ? lastFull : half || lastFull || cells[cells.length - 1]);
        // Against the same month a year earlier, over the pairs filed in both.
        const both = now.i >= 12 ? list.filter(p => monthOf(p, now.i) !== null && monthOf(p, now.i - 12) !== null) : [];
        const [a, b] = [now.i, now.i - 12].map(i => both.reduce((s, p) => s + monthOf(p, i), 0));
        const change = b > 0 ? (a / b - 1) * 100 : null;
        const last12 = full.slice(-12);
        const peak = last12.length === 12 ? [...last12].sort((x, y) => y.t - x.t) : null;
        const tip = c => `${monthName(c.m)} · ${c.cover ? formatMt(c.t) : '자료 없음'}${c.cover && c.cover < FULL ? ` · 연간 물동량의 ${formatPct(c.cover * 100, 0)}만 신고됨` : ''}`;
        return `<div class="bflow-month-chart"><p class="shipping-note"><strong>${escapeHtml(title)}</strong> — ${monthName(now.m)} ${formatMt(now.t)}${now.cover < FULL ? `(연간 물동량의 ${formatPct(now.cover * 100, 0)}에 해당하는 나라만 신고)` : ''}${change === null ? '' : `, ${now.cover < FULL ? '두 해 모두 신고한 곳끼리 보면 ' : ''}전년 같은 달보다 ${Math.abs(change) < 0.5 ? '거의 같음' : `${formatNumber(Math.abs(change), 0)}% ${change > 0 ? '많음' : '적음'}`}`}${peak && peak[11].t > 0 ? `. 자료가 모인 최근 열두 달 중 가장 많은 달은 ${monthName(peak[0].m)}(${formatMt(peak[0].t)}), 가장 적은 달은 ${monthName(peak[11].m)}(${formatMt(peak[11].t)})` : ''}</p>
          <div class="bflow-month-max">${formatMt(max)}</div>
          <div class="bflow-month-bars" role="group" aria-label="${escapeHtml(title)} 월별 물동량" style="grid-template-columns:repeat(${cells.length},minmax(0,1fr))">${cells.map((c, n) => `<button type="button" data-bflow-vol="${c.m}" data-tip="${escapeHtml(tip(c))}" aria-label="${escapeHtml(tip(c))}" aria-pressed="${c.m === monthOn()}"${c.cover >= FULL ? '' : ' class="is-part"'}${n > cells.length * 0.6 ? ' data-side="left"' : ''}><span><i style="height:${c.t ? Math.max(1.5, c.t / max * 100).toFixed(1) : 0}%"></i></span><small>${c.m.endsWith('-01') || (n === 0 && Number(c.m.slice(5)) < 11) ? `<b>${c.m.slice(2, 4)}년</b>` : ''}${Number(c.m.slice(5)) % 3 === 1 ? `${Number(c.m.slice(5))}월` : ''}</small></button>`).join('')}</div></div>`;
      };
      const monthChart = () => {
        if (!monthsReady() || !offered().length) return '';
        const list = monthRows();
        const ids = segsNow(), names = ids.map(id => segOf(id)?.name_ko || id);
        const cargoName = kindOn() ? kindName(kind) : ids.length === segs.length ? '벌크 화물' : ids.length > 3 ? `${names.slice(0, 2).join('·')} 등 ${ids.length}개 화물` : names.join('·');
        const charts = origin === ALL ? [[`세계 ${cargoName} 물동량`, list]]
          : FLOW_DIRS.filter(d => direction === 'both' || direction === d.id).map(d => [`${name(origin)} ${cargoName} ${d.short}`, list.filter(p => dirOf(p, origin) === d.id)]).filter(([, x]) => x.length);
        // The chosen pair of countries: every cargo in view between them.
        const mine = origin === ALL ? list.filter(p => pairKey(p) === orePair) : list.filter(p => flowKey(p, origin) === dest);
        const one = mine.length === 1 ? mine[0] : null;
        if (mine.length) charts.push([`${name(mine[0].origin)} → ${name(mine[0].destination)} ${kindOn() ? kindName(kind) : one ? segOf(one.segment)?.name_ko : cargoName}`, mine]);
        const end = Math.max(...months.map((m, i) => coverageOf(list, i) ? i + 1 : 0)); // the charts share one time axis
        const shown = months.map((m, i) => ({ m, i })).filter(x => coverageOf(list, x.i) >= 0.5).slice(-24);
        return `<div class="flow-voyage"><h3 class="mix-pair-title">월별 물동량</h3>
          ${charts.map(([t, x]) => monthBars(t, x, end)).join('')}
          <div class="mix-legend"><span><i style="background:#38bdf8"></i>자료가 ${formatPct(FULL * 100, 0)} 이상 모인 달</span><span><i class="bflow-part-key"></i>일부 나라만 신고한 달 (실제보다 적게 나옴)</span><span>막대를 누르면 지도와 표가 그 달로 바뀝니다</span></div>
          ${one && monthly.other_side?.[`${one.segment}|${one.origin}|${one.destination}`] !== undefined ? (k => `<p class="shipping-note"><strong>${escapeHtml(name(one.origin))} → ${escapeHtml(name(one.destination))}:</strong> ${monthName(months[k])}부터 ${escapeHtml(name(one.basis === 'mirror_imports' ? one.destination : one.origin))}의 월별 신고가 없는 달은 ${escapeHtml(name(one.basis === 'mirror_imports' ? one.origin : one.destination))} 신고로 채웠습니다. 연간 값과 합계가 다를 수 있습니다.</p>`)(monthly.other_side[`${one.segment}|${one.origin}|${one.destination}`]) : ''}
          <details class="gflow-more"><summary>숫자로 보기</summary>${table(['달'].concat(charts.map(([t]) => ({ label: t, align: 'right' }))), shown.reverse().map(({ m, i }) => `<tr><td>${monthName(m)}</td>${charts.map(([, x]) => { const c = coverageOf(x, i); return `<td style="text-align:right">${c ? formatMt(x.reduce((s, p) => s + (monthOf(p, i) || 0), 0)) : '자료 없음'}${c && c < FULL ? ` <small>(${formatPct(c * 100, 0)}만)</small>` : ''}</td>`; }).join('')}</tr>`).join(''))}</details>
          <p class="shipping-note">UN Comtrade 월별 순중량입니다. 국가 쌍마다 연간 값과 같은 나라의 신고를 쓰고, 그 나라 신고가 없으면 연간 물동량이 비슷할 때만 상대국 신고로 대신합니다. 둘 다 없는 달은 비워 둡니다. 나라마다 신고가 몇 달씩 늦어 최근 달일수록 비어 있습니다. 수출국은 배가 떠난 달, 수입국은 도착한 달에 적어 한 달쯤 어긋날 수 있습니다. 크기·항로 조건은 이 그래프에 적용되지 않습니다.</p></div>`;
      };

      const draw = () => {
        let side;
        let detailHtml;
        sets = setsFor(monthOn());
        allPairs = byPort() ? sets.port : sets.whole;
        if (risk.only()) {
          mount.innerHTML = `${panel('WAR RISK ONLY', `전쟁위험 보험만 보기 — 벌크 (${filterLabel()})`, '<div data-bflow-map></div>')}${risk.panelHtml()}`;
          drawMap();
          return;
        }
        const rows = viewRows();
        if (pick && origin === ALL) {
          detailHtml = pickDetail();
          const lr = laneRows(rows);
          if (!lr.some(r => r.key === selLane)) selLane = null;
          side = table(['국가 쌍', '화물·선형', { label: `해상 (${unit()})`, align: 'right' }, { label: '통상 기간', align: 'right' }],
            [...rows].sort((a, b) => b.sea_t - a.sea_t).slice(0, 15).map(p => `<tr data-bflow-pair="${escapeHtml(p.origin)}|${escapeHtml(p.destination)}" style="cursor:pointer">
              <td style="font-weight:500;color:#f1f5f9">${escapeHtml(name(p.origin))} → ${escapeHtml(name(p.destination))}</td>
              <td><small>${escapeHtml(segOf(p.segment)?.name_ko || '')} · <i class="mix-dot" style="background:${clsOf(p.class)?.color}"></i>${escapeHtml(clsOf(p.class)?.class_ko || '')}</small> ${routeChip(p)}</td>
              <td style="text-align:right;font-weight:600">${formatMt(p.sea_t)}</td>${daysCell(laneByKey.get(p.lane), p.class, p.from_port)}</tr>`).join(''))
            + '<p class="shipping-note">행을 누르면 그 나라 화면에서 해당 국가 쌍이 열립니다.</p>';
        } else if (origin === ALL) {
          const lr = laneRows(rows);
          if (!lr.some(r => r.key === selLane)) selLane = lr[0]?.key || null;
          detailHtml = laneDetail(lr.find(r => r.key === selLane));
          side = table(['항로 (화물별 대표 항구 사이)', { label: `양방향 (${unit()})`, align: 'right' }, '주 선형', { label: '통상 기간', align: 'right' }],
            lr.slice(0, 15).map(r => `<tr data-bflow-pick="${escapeHtml(r.key)}" style="cursor:pointer"${r.key === selLane ? ' class="is-selected"' : ''}>
              <td style="font-weight:500;color:#f1f5f9">${escapeHtml(portName(r.lane.a))} ↔ ${escapeHtml(portName(r.lane.b))}</td>
              <td style="text-align:right;font-weight:600">${formatMt(r.t)}</td>
              <td><small><i class="mix-dot" style="background:${clsOf(top1(r.cls))?.color || '#475569'}"></i>${escapeHtml(clsOf(top1(r.cls))?.class_ko || '')}</small></td>${daysCell(r.lane, top1(r.cls), r.ab >= r.ba ? r.lane.a : r.lane.b)}</tr>`).join(''))
            + (lr.length ? `<p class="shipping-note">상위 15개 · 지도에는 ${lr.length > mapMax() ? `상위 ${formatNumber(mapMax())}개` : `${formatNumber(lr.length)}개 모두`}를 그렸습니다.</p>` : '<p class="shipping-empty">이 조건의 흐름이 없습니다.</p>');
        } else {
          const pr = byPartner();
          if (!pr.some(r => r.key === dest)) dest = pr[0]?.key || null;
          const totalOf = { out: 0, in: 0 };
          pr.forEach(r => { totalOf[r.dir] += r.t; });
          detailHtml = pairDetail(pr.find(r => r.key === dest));
          const partnerTable = list => table(['상대국', { label: `물동량 (${unit()})`, align: 'right' }, { label: '비중', align: 'right' }, '주 선형', { label: '통상 기간', align: 'right' }],
            list.map(r => `<tr data-bflow-pick="${escapeHtml(r.key)}" style="cursor:pointer"${r.key === dest ? ' class="is-selected"' : ''}>
              <td style="font-weight:500;color:#f1f5f9">${dirChip(r.dir)}${escapeHtml(name(r.iso3))}</td>
              <td style="text-align:right;font-weight:600">${formatMt(r.t)}</td>
              <td style="text-align:right">${totalOf[r.dir] ? formatPct(r.t / totalOf[r.dir] * 100, 0) : '—'}</td>
              <td><small><i class="mix-dot" style="background:${clsOf(top1(r.cls))?.color || '#475569'}"></i>${escapeHtml(clsOf(top1(r.cls))?.class_ko || '육로·파이프라인')}</small></td>${(m => daysCell(laneByKey.get(m?.lane), m?.class, m?.from_port))(r.pairs.filter(p => p.lane).sort((x, y) => y.sea_t - x.sea_t)[0])}</tr>`).join(''));
          side = partnerTable(pr.slice(0, 15))
            + (pr.length > 15 ? `<details class="gflow-more"${pr.findIndex(r => r.key === dest) >= 15 ? ' open' : ''}><summary>나머지 ${formatNumber(pr.length - 15)}곳 보기</summary>${partnerTable(pr.slice(15))}</details>` : '')
            + (pr.length ? '' : '<p class="shipping-empty">이 조건의 흐름이 없습니다.</p>');
        }
        // 나라를 고르면 카드도 그 나라의 수출·수입만 (지도 행이 아니라).
        const kpiRows = origin === ALL ? rows : countryRows();
        const sum = k => kpiRows.reduce((s, p) => s + (p[k] || 0), 0);
        const dry = shipTypes.find(t => t.id === 'dry_bulk');
        mount.innerHTML = `
          <div class="shipping-kpi-grid">
            ${(origin === ALL ? [{ head: '', t: sum('sea_t') }] : FLOW_DIRS.filter(d => direction === 'both' || direction === d.id).map(d => ({ head: `${name(origin)} ${d.short} · `, t: countryRows(d.id).reduce((n, p) => n + (p.sea_t || 0), 0) }))).map(x => kpi(`${x.head}${featuredOn() ? '대표 항로' : filterLabel()} — 해상 물동량 (${unit()})`, x.t > 0 ? formatMt(x.t) : '없음', monthOn() ? `UN Comtrade 월별 신고 · 자료가 있는 국가 쌍` : `UN Comtrade ${escapeHtml(asArray(mix.years).join('·'))}년 중 최신 · 지도에 그린 국가 쌍`)).join('')}
            ${kpi(`항차 (${unit()})`, formatNumber(sum('voyages'), 0), '대표 선형 1척당 적재량 기준')}
            ${kpi('필요 선박', `약 ${formatNumber(sum('ships'), 0)}척`, monthOn() ? '그 달의 속도로 1년 내내 나른다고 볼 때' : '만재 편도 + 빈 배 귀항 + 하역')}
          </div>
          ${panel('WHERE THE BULK GOES', `${pick ? picks.find(x => x.id === pick)?.label : origin === ALL ? (featuredOn() ? '대표 벌크 항로' : '주요 벌크 항로') : `${name(origin)}의 벌크 흐름`} — ${filterLabel()}`, `
            ${nothingPicked() ? row('보기', btn('bflow-scope', 'featured', scope === 'featured', '대표 항로') + btn('bflow-scope', 'all', scope === 'all', '전체 노선')) : ''}
            ${row('선종', [btn('bflow-type', 'all', type === 'all', '전체')].concat(shipTypes.map(t => btn('bflow-type', t.id, type === t.id, t.name_ko))).join(''))}
            ${subsOf(type) ? row('화물', [btn('bflow-sub', 'all', sub === 'all', type === 'gas' ? '전체 가스선' : '전체 탱커')].concat(subsOf(type).map(x => btn('bflow-sub', x.id, sub === x.id, x.name_ko, null, none({ sub: x.id, cls: 'all' })))).join('')) : ''}
            ${type === 'dry_bulk' ? row('화물', [btn('bflow-cargo', 'all', cargo === 'all', '전체 건화물')].concat(dry.segments.map(id => btn('bflow-cargo', id, cargo === id, segOf(id)?.name_ko, segOf(id)?.color, none({ cargo: id })))).join('')) : ''}
            ${kindRow()}
            ${type === 'dry_bulk' && krCoal ? row('바로 가기', krButton()) : ''}
            ${type === 'all' ? '' : row('크기', [btn('bflow-cls', 'all', cls === 'all', '전체')].concat(classesShown().map(c => btn('bflow-cls', c.id, cls === c.id, `${c.class_ko}${c.size_short ? ` ${c.size_short}` : ''}`, c.color, none({ cls: c.id })))).join(''))}
            ${type === 'all'
              ? row('주요 항로', [btn('bflow-route', '', !pick && !baltic, '전체')].concat(krCoal ? [krButton()] : [], picks.map(x => btn('bflow-route', x.id, pick === x.id, x.label, null, none({ pick: x.id, origin: ALL, baltic: null })))).join(''))
              // 선종을 고르면 그 선종의 기준으로: 건화물은 BDI 정기용선(TC) 바스켓 항로, 탱커·가스선은
              // 운임지수 항로(TD·TC·BLNG·BLPG). 그 아래 지수에 없는 주요 흐름.
              : (type === 'dry_bulk'
                ? row('BDI TC 항로', [btn('bflow-tcpick', '', !tc, '전체')].concat(tcShown().map(r => btn('bflow-tcpick', r.id, tc === r.id,
                    `${r.id.replace('_', '/')} ${String(r.def_ko || '').split(' (')[0]}`, clsOf(tcBaskets.find(x => x.id === r.basket)?.class)?.color, none({ tc: r.id, baltic: null, pick: null, origin: ALL })))).join(''))
                : row('운임지수 항로', [btn('bflow-std', '', !baltic, '전체')].concat(routesShown().filter(r => r.code)
                    .map(r => btn('bflow-std', r.id, baltic === r.id, `${r.code} ${r.name_ko}`, null, none({ baltic: r.id, pick: null, origin: ALL })))).join('')))
              + (routesShown().some(r => !r.code || type === 'dry_bulk') ? row('주요 흐름 (선형은 모델 가정)', routesShown().filter(r => !r.code || type === 'dry_bulk')
                    .map(r => btn('bflow-std', r.id, baltic === r.id, `${r.code ? `${r.code} ` : ''}${r.name_ko}`, null, none({ baltic: r.id, pick: null, origin: ALL }))).join('')) : '')}
            ${tc && type !== 'dry_bulk' ? `<p class="shipping-note">BDI TC 항로로 좁힘: <strong>${escapeHtml(tc)} ${escapeHtml(tcRoutes.find(r => r.id === tc)?.def_ko || '')}</strong> <button type="button" class="shipping-link-button" data-bflow-tc-clear>해제</button></p>` : ''}
            ${baltic && routeOf(baltic)?.note_ko ? `<div class="shipping-callout bflow-route-note"><strong>${escapeHtml(routeOf(baltic).code ? `${routeOf(baltic).code} ` : '')}${escapeHtml(routeOf(baltic).name_ko)}</strong>${routeOf(baltic).sts ? ' <span class="impact-kind is-war">그림자 선대 · 환적(STS)</span>' : ''}<br>${escapeHtml(routeOf(baltic).note_ko)}${String(baltic).startsWith('rus_') && shadow ? (k => k ? `<br><strong>최신 KSE 트래커 (${escapeHtml(k.month)}):</strong> 러시아 원유·제품의 ${formatPct(k.shadow_share_total, 1)}를 그림자 선대가 실었고, 그 물량의 ${formatPct(k.eu_designated_share_of_shadow || 0, 0)}는 이미 EU 제재 지정 선박. <button type="button" class="shipping-link-button" data-shipping-view="shipping_shadow">그림자 선대 화면 →</button>` : '')([...asArray(shadow.kse?.months)].reverse().find(m => finite(m.shadow_share_total))) : ''}${routeOf(baltic).sts ? `<br><small style="color:#94a3b8">지도의 ◇ 표시 = 보도된 환적 해역. 출처: ${asArray(mix.shadow_fleet?.sources).map(x => `<a href="${escapeHtml(x.url)}" target="_blank" rel="noopener">${escapeHtml(x.name)}</a>`).join(' · ')}</small>` : ''}</div>` : ''}
            ${baltic && type === 'all' ? `<p class="shipping-note">운임지수 항로로 좁힘: <strong>${escapeHtml(routeOf(baltic)?.code || '')} ${escapeHtml(routeOf(baltic)?.name_ko || '')}</strong> <button type="button" class="shipping-link-button" data-bflow-baltic-clear>해제</button></p>` : ''}
            ${volumeRow()}
            ${countryToggle(sortedCountries, asArray(mix.groups), c => c.group, origin, openGroup, 'bflow')}
            <div class="shipping-sim-row">
              ${monthSelect()}
            </div>
            ${origin === ALL ? '' : dirToggle('bflow-direction', direction, id => (t => t > 0 ? formatMt(t) : '없음')(countryRows(id).reduce((n, p) => n + (p.sea_t || 0), 0)))}
            ${featuredOn() ? `<p class="shipping-note" style="margin:4px 0">운임지수 구간과 주요 흐름(${formatNumber(routes.length)}개 정의)에 해당하는 노선만 그렸습니다 — 해상 물동량의 ${formatPct(rows.reduce((s, p) => s + p.sea_t, 0) / Math.max(1, drawn().reduce((s, p) => s + p.sea_t, 0)) * 100, 0)}. 선종·크기·화물·주요 항로·나라를 고르면 그 조건의 노선이 모두 나옵니다.</p>` : ''}
            ${emptyHelp()}${monthGaps()}
            <div data-bflow-map></div>
            ${monthChart()}
            ${voyageHtml()}
            <div class="mix-map-grid">
              <div class="mix-pair">${detailHtml}</div>
              <div class="gflow-side">${side}</div>
            </div>
            <p class="shipping-note">${escapeHtml(mix.boundary_ko || '')} 화물마다 나라의 대표 항구에서 바다 최단 경로로 이었고, ${escapeHtml(splitNames())}은 주요 항구 여러 곳으로 나눴으며, 그 선형이 만재로 못 지나는 통로(VLCC의 수에즈, 케이프사이즈의 파나마)는 피했습니다. 실제 항차가 아니라 국가 쌍 물동량이 지나는 바닷길입니다.</p>`,
            badge('공식 통계 + 계산', 'estimated', `UN Comtrade · ${formatDate(mix.generated_at)} 계산`))}
          ${kindPanel()}
          ${orePanel()}
          ${kindOn() && krShown() ? '<p class="shipping-note"><strong>아래 한국행 석탄 표는 종류를 나누지 않은 연간 합계입니다.</strong></p>' : ''}
          ${krPanel()}
          ${tcPanel()}
          ${routePanel()}
          ${monthOn() || kindOn() ? '<p class="shipping-note"><strong>아래 표부터는 연간 물동량입니다.</strong> 선종·크기별, 해협·회랑별 값은 고른 달이나 석탄 종류에 따라 바뀌지 않습니다.</p>' : ''}
          ${classPanel()}
          ${risk.panelHtml()}
          ${sizePanel()}
          ${corridorPanel()}
          ${rulesPanel()}`;
        drawMap();
        drawKrMap();
        mount.querySelectorAll('[data-bflow-krcoal]').forEach(el => el.addEventListener('click', () => {
          type = 'dry_bulk'; sub = 'all'; cargo = 'coal'; cls = 'all'; baltic = null; tc = null;
          chooseCountry('KOR');
          mount.querySelector('[data-bflow-kr-map]')?.scrollIntoView?.({ behavior: 'smooth', block: 'center' });
        }));
        mount.querySelectorAll('[data-bflow-ore-pair]').forEach(el => el.addEventListener('click', () => { orePair = el.dataset.bflowOrePair; oreCell = null; draw(); }));
        mount.querySelectorAll('[data-bflow-ore-cell]').forEach(el => {
          const choose = () => { oreCell = el.dataset.bflowOreCell; draw(); };
          el.addEventListener('click', choose);
          el.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(); } });
        });
        mount.querySelectorAll('[data-bflow-kr-to]').forEach(el => el.addEventListener('click', () => { krTo = el.dataset.bflowKrTo; draw(); }));
        mount.querySelectorAll('tr[data-bflow-kr-from]').forEach(el => el.addEventListener('click', () => pickKr(el.dataset.bflowKrFrom)));
        const reset = () => {
          selLane = null; dest = null;
          if (type === 'all') cls = 'all';
          // A cargo that only moves the other way would leave the map empty.
          if (origin !== ALL && direction !== 'both' && !(tonnesWith({}) > 0)) direction = 'both';
          if (cls !== 'all' && !classesShown().some(c => c.id === cls)) cls = 'all';
          if (baltic && type !== 'all' && !routesShown().some(r => r.id === baltic)) baltic = null;
          if (tc && type !== 'all' && (type !== 'dry_bulk' || !tcShown().some(r => r.id === tc))) tc = null;
        };
        mount.querySelectorAll('[data-bflow-kind]').forEach(el => el.addEventListener('click', () => { kind = el.dataset.bflowKind; reset(); draw(); }));
        mount.querySelectorAll('[data-bflow-vol]').forEach(el => el.addEventListener('click', () => pickVolume(el.dataset.bflowVol || null)));
        mount.querySelector('[data-bflow-vol-select]')?.addEventListener('change', e => pickVolume(e.target.value || null));
        mount.querySelectorAll('[data-bflow-type]').forEach(el => el.addEventListener('click', () => { type = el.dataset.bflowType; sub = 'all'; cls = 'all'; cargo = 'all'; baltic = null; tc = null; if (type !== 'all') pick = null; reset(); draw(); }));
        mount.querySelectorAll('[data-bflow-sub]').forEach(el => el.addEventListener('click', () => { sub = el.dataset.bflowSub; baltic = null; reset(); draw(); }));
        mount.querySelectorAll('[data-bflow-cargo]').forEach(el => el.addEventListener('click', () => { cargo = el.dataset.bflowCargo; baltic = null; reset(); draw(); }));
        mount.querySelectorAll('[data-bflow-cls]').forEach(el => el.addEventListener('click', () => { cls = el.dataset.bflowCls; baltic = null; reset(); draw(); }));
        mount.querySelectorAll('[data-bflow-route]').forEach(el => el.addEventListener('click', () => { pick = el.dataset.bflowRoute || null; origin = ALL; reset(); draw(); }));
        // 선종 안에서 대표 항로 고르기: 선종·화물은 그대로 두고 그 항로로만 좁힌다.
        mount.querySelectorAll('.bflow-route-note [data-shipping-view]').forEach(el => el.addEventListener('click', () => document.querySelector(`.dropdown a[data-target="${el.dataset.shippingView}"]`)?.click()));
        mount.querySelectorAll('[data-bflow-tcpick]').forEach(el => el.addEventListener('click', () => { tc = el.dataset.bflowTcpick || null; baltic = null; pick = null; origin = ALL; reset(); draw(); }));
        mount.querySelectorAll('[data-bflow-std]').forEach(el => el.addEventListener('click', () => { baltic = el.dataset.bflowStd || null; pick = null; tc = null; origin = ALL; reset(); draw(); }));
        mount.querySelectorAll('[data-bflow-class]').forEach(el => el.addEventListener('click', () => { type = el.dataset.bflowRowType; sub = el.dataset.bflowRowSub; cls = el.dataset.bflowClass; cargo = 'all'; baltic = null; reset(); draw(); }));
        mount.querySelectorAll('[data-bflow-baltic]').forEach(el => el.addEventListener('click', () => {
          const r = routeOf(el.dataset.bflowBaltic);
          baltic = r.id; tc = null; type = 'all'; sub = 'all'; cls = 'all'; cargo = 'all'; pick = null; origin = ALL; reset(); draw();
          mount.querySelector('[data-bflow-map]')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }));
        mount.querySelectorAll('[data-bflow-scope]').forEach(el => el.addEventListener('click', () => { scope = el.dataset.bflowScope; reset(); draw(); }));
        mount.querySelectorAll('[data-bflow-tc]').forEach(el => el.addEventListener('click', () => {
          tc = el.dataset.bflowTc; baltic = null; pick = null; origin = ALL; cargo = 'all'; reset(); draw();
          mount.querySelector('[data-bflow-map]')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }));
        mount.querySelectorAll('[data-bflow-lngprice]').forEach(el => el.addEventListener('change', () => { const v = Number(el.value); if (Number.isFinite(v) && v >= 0) { lngPrice = v; draw(); } }));
        mount.querySelector('[data-bflow-tc-clear]')?.addEventListener('click', () => { tc = null; reset(); draw(); });
        mount.querySelector('[data-bflow-baltic-clear]')?.addEventListener('click', () => { baltic = null; reset(); draw(); });
        mount.querySelectorAll('[data-bflow-group]').forEach(el => el.addEventListener('click', () => { openGroup = openGroup === el.dataset.bflowGroup ? null : el.dataset.bflowGroup; draw(); }));
        mount.querySelectorAll('[data-bflow-country-pick]').forEach(el => el.addEventListener('click', () => chooseCountry(el.dataset.bflowCountryPick === origin ? ALL : el.dataset.bflowCountryPick)));
        mount.querySelectorAll('[data-bflow-direction]').forEach(el => el.addEventListener('click', () => { direction = nextDirection(direction, el.dataset.bflowDirection); dest = null; draw(); }));
        const relax = JSON.parse(mount.querySelector('[data-bflow-relax-data]')?.textContent || '[]');
        mount.querySelectorAll('[data-bflow-relax]').forEach(el => el.addEventListener('click', () => {
          const over = relax[Number(el.dataset.bflowRelax)] || {};
          if ('type' in over) type = over.type;
          if ('sub' in over) sub = over.sub;
          if ('cargo' in over) cargo = over.cargo;
          if ('cls' in over) cls = over.cls;
          if ('pick' in over) pick = over.pick;
          if ('baltic' in over) baltic = over.baltic;
          if ('tc' in over) tc = over.tc;
          if ('direction' in over) direction = over.direction;
          if ('origin' in over) origin = over.origin;
          reset(); draw();
        }));
        mount.querySelectorAll('.gflow-side [data-bflow-pick]').forEach(el => el.addEventListener('click', () => pickLane(el.dataset.bflowPick)));
        mount.querySelectorAll('[data-bflow-pair]').forEach(el => el.addEventListener('click', () => {
          const [a, b] = el.dataset.bflowPair.split('|');
          pick = null; origin = a; direction = 'both'; dest = `out:${b}`; draw();
        }));
      };
      mount.addEventListener('click', e => {
        const go = e.target.closest?.('[data-gflow-goto]');
        if (go) document.querySelector(`.dropdown a[data-target="${go.dataset.gflowGoto}"]`)?.click();
      });
      bindMonths(mount, () => draw());
      draw();
    }).catch(() => {
      if (!mount.isConnected) return;
      mount.innerHTML = '<p class="shipping-empty">벌크 화물 자료가 아직 없습니다 (매월 9일 갱신).</p>';
    });
  };

  // ------------------------------------------------------- 해협 노출도
  // 나라별로 수입·수출 화물 중 몇 %가 어느 해협을 지나는지. 계산은
  // cargo-exposure.js(window.CargoExposure)가 하고, 여기서는 그리기만 한다.
  // 벌크와 컨테이너 국가 쌍은 글로벌 화물 흐름과 같은 파일을 쓴다.
  const EXPO_MIN = { t: 1e6, usd: 1e9 };   // 순위표에서 교역이 너무 작은 나라는 뺀다
  // 대표 카드 순서: 비중만 보면 몇 백 해리만 돌면 되는 해협이 앞에 선다. 우회로가
  // 없으면 가장 크게, 그다음은 우회 거리(1,000해리당 1, 최대 5)를 곱해 줄 세운다.
  const expoImpact = cell => cell.share * (cell.stranded_share >= cell.share * 0.5 ? 10 : Math.min(5, (cell.avg_extra_nm || 0) / 1000));
  const expoState = { mode: 'country', dir: 'import', iso: 'CHN', corridor: 'hormuz', seg: null, cell: null };

  const renderExposure = (data, root) => {
    const segs = window.location.pathname.split('/').slice(2).filter(Boolean);
    if (segs[0] === 'country' || segs[0] === 'corridor') expoState.mode = segs[0];
    if (expoState.mode === 'country' && segs[1]) expoState.iso = segs[1].toUpperCase();
    if (expoState.mode === 'corridor' && segs[1]) { expoState.corridor = segs[1]; expoState.seg = segs[2] || expoState.seg; }

    root.innerHTML = pageShell('shipping_exposure', '<div data-expo><p class="shipping-empty">국가 쌍 교역 자료를 불러오는 중…</p></div>', data);
    const mount = root.querySelector('[data-expo]');
    const engine = window.CargoExposure;
    if (!engine) { mount.innerHTML = '<p class="shipping-empty">노출도 계산 모듈을 불러오지 못했습니다.</p>'; return; }

    Promise.all([loadExposureModel(), loadWorldGeo().catch(() => null)]).then(([{ model, bulk }, geo]) => {
      if (!mount.isConnected) return;
      const corridorName = id => model.corridors.find(c => c.id === id)?.name_ko || id;
      const fmtQ = (q, unit) => unit === 'usd' ? formatUsdShort(q) : formatMt(q);
      const points = asArray(data.ui?.chokepoints);
      const simIds = new Set(asArray(data.ui?.baseScenarios).map(s => s.chokepoint_id).filter(Boolean));
      const name = iso => model.names[iso] || iso;
      const pct = v => formatPct(v * 100, v > 0 && v < 0.01 ? 1 : 0);

      const detourText = (cell, short = false) => {
        if (cell.stranded_share > 0 && cell.stranded_share >= cell.share * 0.5) return short ? '우회로 없음' : '바다로 돌아갈 길이 없습니다(항만이 해협 안쪽).';
        if (finite(cell.avg_extra_nm)) return short ? `+${formatNumber(cell.avg_extra_nm)}해리` : `막히면 평균 +${formatNumber(cell.avg_extra_nm)}해리를 돌아갑니다.`;
        return short ? '우회' : '막히면 다른 바닷길로 돌아갑니다.';
      };

      const controls = () => `
        <div class="shipping-observed-type-controls shipping-sim-row" role="group" aria-label="보는 방식">
          <button type="button" data-expo-mode="country" aria-pressed="${expoState.mode === 'country'}">나라별</button>
          <button type="button" data-expo-mode="corridor" aria-pressed="${expoState.mode === 'corridor'}">해협별</button>
          <span style="width:12px"></span>
          <button type="button" data-expo-dir="import" aria-pressed="${expoState.dir === 'import'}">수입</button>
          <button type="button" data-expo-dir="export" aria-pressed="${expoState.dir === 'export'}">수출</button>
        </div>`;

      const verb = () => expoState.dir === 'import' ? '수입' : '수출';

      // ---- 나라별
      const countryView = () => {
        const isos = Object.keys(model.flows[expoState.dir]).filter(iso => model.names[iso]).sort((a, b) => name(a).localeCompare(name(b), 'ko'));
        if (!isos.includes(expoState.iso)) expoState.iso = isos.includes('CHN') ? 'CHN' : isos[0];
        const rows = engine.countryMatrix(model, expoState.iso, expoState.dir);
        const cols = model.corridors.filter(c => rows.some(r => r.cells[c.id]));
        const big = rows.flatMap(r => Object.entries(r.cells).map(([c, cell]) => ({ r, c, cell })))
          .filter(x => x.r.total >= EXPO_MIN[x.r.segment.unit] && x.cell.share >= 0.2)
          .sort((a, b) => expoImpact(b.cell) - expoImpact(a.cell)).slice(0, 4);
        if (!expoState.cell && big[0]) expoState.cell = `${big[0].r.segment.id}|${big[0].c}`;
        const heat = cell => {
          if (!cell) return '';
          const a = Math.min(0.85, 0.12 + cell.share * 0.75);
          return cell.stranded_share >= cell.share * 0.5 ? `background:rgba(239,68,68,${a})` : `background:rgba(245,158,11,${a})`;
        };
        const body = rows.map(r => `<tr>
            <td><i class="mix-dot" style="background:${r.segment.color}"></i>${escapeHtml(r.segment.name_ko)}</td>
            <td style="text-align:right;color:#94a3b8">${fmtQ(r.total, r.segment.unit)}</td>
            ${cols.map(c => {
              const cell = r.cells[c.id];
              const key = `${r.segment.id}|${c.id}`;
              return `<td class="expo-cell${expoState.cell === key ? ' is-active' : ''}" style="${heat(cell)}">${cell ? `<button type="button" data-expo-cell="${key}" title="${escapeHtml(`${r.segment.name_ko} ${verb()} 중 ${corridorName(c.id)} 경유 ${fmtQ(cell.q, r.segment.unit)}`)}">${pct(cell.share)}</button>` : '<span>·</span>'}</td>`;
            }).join('')}
          </tr>`).join('');
        const [segId, corrId] = String(expoState.cell || '').split('|');
        const sel = rows.find(r => r.segment.id === segId);
        const cell = sel?.cells[corrId];
        const detail = !cell ? '' : `
          <div class="shipping-callout expo-detail">
            <strong>${escapeHtml(name(expoState.iso))} ${escapeHtml(sel.segment.name_ko)} ${verb()}</strong> ${fmtQ(sel.total, sel.segment.unit)} 중
            <strong>${fmtQ(cell.q, sel.segment.unit)} (${pct(cell.share)})</strong>이 ${escapeHtml(corridorName(corrId))}을 지납니다. ${detourText(cell)}
            <div style="margin-top:8px">${cell.partners.slice(0, 6).map(([iso, q]) => `<span class="shipping-chip">${escapeHtml(name(iso))} ${fmtQ(q, sel.segment.unit)}</span>`).join(' ')}</div>
            <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="shipping-link-button" data-expo-goto="${escapeHtml(corrId)}|${escapeHtml(segId)}">${escapeHtml(corridorName(corrId))}을 지나는 다른 나라 보기 →</button>
              ${simIds.has(corrId) ? `<button type="button" class="shipping-link-button" data-open-simulator="${escapeHtml(corrId)}">봉쇄 시 영향 →</button>` : ''}
            </div>
          </div>`;
        return `
          <div class="shipping-sim-row" style="margin:8px 0 12px">
            <label class="shipping-panel-kicker" for="expo-country" style="margin-right:8px">나라</label>
            <select id="expo-country" data-expo-country class="shipping-select">${isos.map(iso => `<option value="${iso}"${iso === expoState.iso ? ' selected' : ''}>${escapeHtml(name(iso))}</option>`).join('')}</select>
          </div>
          ${big.length ? `<p class="shipping-note" style="margin:0 0 6px">막혔을 때 충격이 큰 순서 (우회로 없음 → 긴 우회)</p><div class="shipping-kpi-grid">${big.map(x => kpi(`${x.r.segment.name_ko} ${verb()} · ${corridorName(x.c)}`, pct(x.cell.share), `${fmtQ(x.cell.q, x.r.segment.unit)} · ${detourText(x.cell, true)}`)).join('')}</div>` : `<p class="shipping-note">${escapeHtml(name(expoState.iso))}의 ${verb()}은 어느 해협에도 20% 넘게 기대지 않습니다.</p>`}
          ${rows.length ? `<div class="shipping-table-wrap"><table class="shipping-table expo-matrix">
            <thead><tr><th>품목</th><th style="text-align:right">${verb()} 총량</th>${cols.map(c => `<th>${escapeHtml(c.name_ko)}</th>`).join('')}</tr></thead>
            <tbody>${body}</tbody></table></div>` : `<p class="shipping-empty">${escapeHtml(name(expoState.iso))}의 ${verb()} 자료가 없습니다.</p>`}
          <div class="mix-legend"><span><i style="background:rgba(239,68,68,.7)"></i>막히면 바다로 돌아갈 길 없음</span><span><i style="background:rgba(245,158,11,.7)"></i>막히면 우회</span><span>칸을 누르면 상대국이 나옵니다</span></div>
          ${detail}`;
      };

      // ---- 해협별
      const corridorView = () => {
        if (!model.corridors.some(c => c.id === expoState.corridor)) expoState.corridor = model.corridors[0]?.id;
        const totals = engine.corridorTotals(model, expoState.corridor);
        if (!totals.some(t => t.segment.id === expoState.seg)) {
          const bulkTop = totals.filter(t => t.segment.unit === 't').sort((a, b) => b.q - a.q)[0];
          expoState.seg = (bulkTop || totals[0])?.segment.id || null;
        }
        const seg = model.segments.find(s => s.id === expoState.seg);
        const rankingAll = seg ? engine.corridorRanking(model, expoState.corridor, seg.id, expoState.dir, { minTotal: EXPO_MIN[seg.unit] }) : [];
        const inside = rankingAll.filter(r => engine.insideCorridor(model, r.iso3, expoState.corridor));
        const ranking = rankingAll.filter(r => !inside.includes(r));
        const lanes = seg ? engine.corridorLanes(model, expoState.corridor, seg.id).slice(0, 30) : [];
        const maxQ = Math.max(1, ...lanes.map(l => l.q));
        const point = points.find(p => p.id === expoState.corridor);
        const [cx, cy] = point?.coordinates ? [gX(gWrap(point.coordinates[0])), gY(point.coordinates[1])] : [null, null];
        const map = !lanes.length ? '' : `<div class="cascade-map-wrap" style="margin:10px 0"><svg viewBox="0 0 ${GMAP.W} ${GMAP.H}" class="cascade-map-svg" role="img" aria-label="${escapeHtml(corridorName(expoState.corridor))}을 지나는 ${escapeHtml(seg.name_ko)} 항로">
            <rect width="${GMAP.W}" height="${GMAP.H}" fill="#0b1220" />
            <path d="${gLand(geo)}" fill="#1e293b" stroke="#334155" stroke-width="0.4" />
            ${lanes.map(l => gPathWrapped(l.lane.path, `fill="none" stroke="${seg.color}" stroke-width="${(0.8 + 6 * Math.sqrt(l.q / maxQ)).toFixed(1)}" stroke-linecap="round" opacity="0.65"`, `<title>${escapeHtml(`${l.lane.a} ↔ ${l.lane.b} · ${fmtQ(l.q, seg.unit)}/년`)}</title>`)).join('')}
            ${cx !== null ? `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="9" fill="none" stroke="#f87171" stroke-width="2" /><text x="${(cx + 12).toFixed(1)}" y="${(cy - 8).toFixed(1)}" class="cascade-lane-label is-closed">${escapeHtml(corridorName(expoState.corridor))}</text>` : ''}
          </svg></div>`;
        const rowsHtml = ranking.slice(0, 15).map(r => `<tr>
            <td>${escapeHtml(r.name_ko)}</td>
            <td style="text-align:right;color:#94a3b8">${fmtQ(r.total, seg.unit)}</td>
            <td style="text-align:right">${fmtQ(r.q, seg.unit)}</td>
            <td><div class="expo-bar"><i style="width:${(r.share * 100).toFixed(1)}%;background:${r.stranded_share >= r.share * 0.5 ? '#ef4444' : '#f59e0b'}"></i><span>${pct(r.share)}</span></div></td>
            <td style="color:#94a3b8">${detourText(r, true)}</td>
            <td style="color:#94a3b8">${r.partners.slice(0, 3).map(([iso]) => escapeHtml(name(iso))).join(', ')}</td>
          </tr>`).join('');
        return `
          <div class="shipping-observed-window-controls shipping-sim-row" role="group" aria-label="해협 선택" style="margin:8px 0">
            ${model.corridors.map(c => `<button type="button" data-expo-corridor="${escapeHtml(c.id)}" aria-pressed="${c.id === expoState.corridor}">${escapeHtml(c.name_ko)}</button>`).join('')}
          </div>
          <p class="shipping-panel-kicker shipping-sim-caption">${escapeHtml(corridorName(expoState.corridor))}을 지나는 화물 (연)</p>
          <div class="shipping-sim-row" style="display:flex;flex-wrap:wrap;gap:6px">
            ${totals.map(t => `<button type="button" class="shipping-chip expo-seg${t.segment.id === expoState.seg ? ' is-active' : ''}" data-expo-seg="${escapeHtml(t.segment.id)}"><i class="mix-dot" style="background:${t.segment.color}"></i>${escapeHtml(t.segment.name_ko)} ${fmtQ(t.q, t.segment.unit)}</button>`).join('')}
          </div>
          ${map}
          ${seg ? `<h3 class="expo-h">${escapeHtml(seg.name_ko)} ${verb()}을 ${escapeHtml(corridorName(expoState.corridor))}에 가장 많이 기대는 나라</h3>
          ${ranking.length ? table(['나라', { label: `${verb()} 총량`, align: 'right' }, { label: '해협 경유', align: 'right' }, '비중', '막히면', '주요 상대국'], rowsHtml) : '<p class="shipping-empty">해당하는 나라가 없습니다.</p>'}
          <p class="shipping-note">${verb()} 총량이 ${seg.unit === 'usd' ? '연 10억 달러' : '100만t'} 미만인 나라는 순위에서 뺐습니다.${inside.length ? ` 항만이 해협 안쪽이라 바다 교역 거의 전부가 이 해협을 지나는 나라는 따로 둡니다: ${inside.map(r => `${escapeHtml(r.name_ko)} ${pct(r.share)}`).join(', ')}.` : ''}</p>` : '<p class="shipping-empty">이 해협을 지나는 화물이 모델에 없습니다.</p>'}
          ${simIds.has(expoState.corridor) ? `<button type="button" class="shipping-link-button" data-open-simulator="${escapeHtml(expoState.corridor)}">${escapeHtml(corridorName(expoState.corridor))} 봉쇄 시뮬레이터 →</button>` : ''}`;
      };

      const method = `<p class="shipping-note" style="margin-top:16px">
          비중 = 그 나라 해당 품목 ${'수입·수출'} 총량(국가 쌍 목록 기준, 육로·파이프라인 포함) 중 바닷길로 그 해협을 지나는 양.
          벌크는 UN Comtrade 연간 순중량(${escapeHtml(asArray(bulk?.years).join('·') || '—')})을 대표 항만 사이 최단 항로에 얹고, 선형별로 못 지나는 해협(VLCC의 수에즈 등)은 돌아가는 길로 셌습니다.
          컨테이너는 컨테이너 품목 교역액(연환산)입니다. 대만 해협은 루손해협 경유 등 대만 주변을 지나는 항로를 함께 셉니다.
          '우회로 없음'은 선적·도착 항만이 해협 안쪽이라 바다로는 돌아갈 수 없는 경우(예: 페르시아만 안 항만)입니다.
          희망봉은 다른 해협이 막혔을 때의 우회로라 열에서 뺐습니다. 대표 항만 하나로 나라를 대신하므로 홍해·지중해 양쪽에 항만이 있는 나라 등은 실제보다 높거나 낮게 나올 수 있습니다.</p>`;

      const draw = () => {
        mount.innerHTML = controls() + (expoState.mode === 'country' ? countryView() : corridorView()) + method;
        const segsUrl = expoState.mode === 'country' ? ['country', expoState.iso] : ['corridor', expoState.corridor, expoState.seg].filter(Boolean);
        shipSyncUrl('shipping_exposure', segsUrl, { replace: true });
        mount.querySelectorAll('[data-expo-mode]').forEach(b => b.addEventListener('click', () => { expoState.mode = b.dataset.expoMode; draw(); }));
        mount.querySelectorAll('[data-expo-dir]').forEach(b => b.addEventListener('click', () => { expoState.dir = b.dataset.expoDir; expoState.cell = null; draw(); }));
        mount.querySelector('[data-expo-country]')?.addEventListener('change', e => { expoState.iso = e.target.value; expoState.cell = null; draw(); });
        mount.querySelectorAll('[data-expo-cell]').forEach(b => b.addEventListener('click', () => { expoState.cell = b.dataset.expoCell; draw(); }));
        mount.querySelectorAll('[data-expo-goto]').forEach(b => b.addEventListener('click', () => {
          const [c, s] = b.dataset.expoGoto.split('|');
          Object.assign(expoState, { mode: 'corridor', corridor: c, seg: s });
          draw();
        }));
        mount.querySelectorAll('[data-expo-corridor]').forEach(b => b.addEventListener('click', () => { expoState.corridor = b.dataset.expoCorridor; expoState.seg = null; draw(); }));
        mount.querySelectorAll('[data-expo-seg]').forEach(b => b.addEventListener('click', () => { expoState.seg = b.dataset.expoSeg; draw(); }));
        mount.querySelectorAll('[data-open-simulator]').forEach(b => b.addEventListener('click', () => openSimulatorFor(b.dataset.openSimulator, 'impact')));
      };
      draw();
    }).catch(error => {
      console.error('exposure failed', error);
      if (mount.isConnected) mount.innerHTML = '<p class="shipping-empty">해협 노출도를 계산하지 못했습니다.</p>';
    });
  };

  // ⑤ 영향 화물·수입국 (봉쇄 시뮬레이터). 해협 노출도와 같은 모델에 봉쇄 기간과
  // 강도만 곱한다: 우회로 없는 화물은 그만큼 끊기고, 나머지는 돌아가느라 늦는다.
  let exposureModelPromise = null;
  const loadExposureModel = () => {
    if (!exposureModelPromise) {
      exposureModelPromise = Promise.all([
        loadBulkMix().catch(() => null), loadBulkLanes().catch(() => null),
        loadGlobalMix().catch(() => null), loadGlobalLanes().catch(() => null)
      ]).then(([bulk, bulkLanes, container, containerLanes]) => {
        if (!window.CargoExposure) throw new Error('cargo-exposure.js 없음');
        if (!bulk && !container) throw new Error('교역 자료 없음');
        return { model: window.CargoExposure.build({ bulk, bulkLanes, container, containerLanes }), bulk, container };
      });
      exposureModelPromise.catch(() => { exposureModelPromise = null; });
    }
    return exposureModelPromise;
  };
  const loadEnergyBalance = lazyJson('/public/data/energy_balance_outlook_v1.json');
  const loadFuelConsumption = lazyJson('/public/data/fuel_consumption_v1.json');
  // 나라별 연간 수요(PJ). 에너지 수급 전망(15개 경제권, 더 최신)을 먼저 쓰고,
  // 없으면 Energy Institute 통계(OWID 재배포, fuel_consumption_v1)를 쓴다.
  const demandPjOf = (balance, consumption, iso, fuel) => {
    const series = ['coal', 'gas'].includes(fuel) ? balance?.regions?.[iso]?.annual?.[fuel]?.actual : null;
    const last = Array.isArray(series) ? series[series.length - 1] : null;
    if (last && last.value > 0) return { pj: last.value, year: last.period, src: 'outlook' };
    const c = consumption?.countries?.[iso]?.[fuel];
    if (c && c.t > 0) return { t: c.t, year: c.year, src: 'usda' };
    return c && c.pj > 0 ? { pj: c.pj, year: c.year, src: 'ei' } : null;
  };
  const FUEL_KO = { gas: '가스', coal: '석탄', oil: '석유', grain: '곡물' };
  // 시나리오 상태: 해협(cp)이 바뀌면 그 해협의 첫 시나리오로 다시 채운다.
  const impactState = { cp: null, preset: null, days: 14, mode: 1, corridors: [], iso: 'CHN', layer: 't', view: 'corridor', route: null };

  const loadRegimes = lazyJson('/public/data/chokepoint_regimes_v1.json');
  // 시뮬레이터 해협 목록에 없는 해협의 위치(지도 핀·항로 순서용). 대만 해협 = bulk_lanes 의 bbox 중심.
  const CP_FALLBACK = { taiwan_strait: { id: 'taiwan_strait', name_ko: '대만 해협', coordinates: [119.8, 24.25] } };
  const cpPoint = (data, id) => asArray(data.ui?.chokepoints).find(x => x.id === id) || CP_FALLBACK[id] || null;
  const SHIP_OF_SEG = seg => seg.unit === 'usd' ? 'container' : seg.group === 'dry_bulk' ? 'dry_bulk' : 'tanker';
  const SHIP_KO = { container: '컨테이너선', dry_bulk: '건화물선', tanker: '탱커·가스선' };
  const KIND_KO = { closure: '전면 중단', restriction: '운영 제한', war: '전쟁 위험', assumed: '가정' };
  const IMPACT_DAY_CHOICES = [1, 3, 6, 7, 14, 28, 56, 90, 180, 365];

  // 해협별 시나리오: 실제 사건(관측 비율) + 가정 전면 봉쇄.
  const impactPresets = (chokepointId, regimes) => {
    const out = asArray(regimes?.events).filter(e => asArray(e.corridors).some(c => c.id === chokepointId)).map(e => {
      const ok = asArray(e.corridors).filter(c => c.status === 'ok');
      // 여러 해협을 함께 막는 사건은 선종별로 가장 많이 줄어든 해협의 비율을 쓴다.
      const ratio = {};
      ['container', 'dry_bulk', 'tanker'].forEach(ship => {
        const vals = ok.map(c => c.ratio?.[ship]).filter(v => finite(v));
        ratio[ship] = vals.length ? Math.min(...vals) : null;
      });
      return { id: e.id, kind: e.kind, name_ko: e.name_ko, corridors: asArray(e.corridors).map(c => c.id), days: e.days_typical || 28,
        ratio, evidence: ok, note_ko: e.note_ko, jwc_area: e.jwc_area };
    });
    out.push({ id: 'assumed_full', kind: 'assumed', name_ko: '전면 봉쇄 (가정)', corridors: [chokepointId], days: 14, ratio: null });
    return out;
  };

  const renderImpactInto = (data, mount, chokepointId) => {
    mount.innerHTML = '<p class="shipping-empty">국가 쌍 교역 자료를 불러오는 중…</p>';
    Promise.all([loadExposureModel(), loadWorldGeo().catch(() => null), loadEnergyBalance().catch(() => null),
      loadFuelConsumption().catch(() => null), loadRegimes().catch(() => null), loadInsurance().catch(() => null)])
      .then(([{ model, bulk, container }, geo, balance, consumption, regimes, insurance]) => {
      if (!mount.isConnected) return;
      const engine = window.CargoExposure;
      const cname = model.corridors.find(c => c.id === chokepointId)?.name_ko;
      if (!cname) { mount.innerHTML = '<p class="shipping-empty">이 해협은 국가 쌍 교역 모델에 없습니다.</p>'; return; }
      const corridorName = id => model.corridors.find(c => c.id === id)?.name_ko || id;
      const presets = impactPresets(chokepointId, regimes);
      if (impactState.cp !== chokepointId || !presets.some(p => p.id === impactState.preset)) {
        const first = presets[0];
        Object.assign(impactState, { cp: chokepointId, preset: first.id, days: first.days, mode: first.ratio ? 'observed' : 1, corridors: first.corridors });
      }
      const preset = () => presets.find(p => p.id === impactState.preset) || presets[presets.length - 1];
      // 선종별로 잃는 통항 비율 (0~1)
      const intensityOf = seg => {
        if (impactState.mode !== 'observed') return Number(impactState.mode);
        const ratio = preset().ratio || {};
        const own = ratio[SHIP_OF_SEG(seg)];
        const vals = Object.values(ratio).filter(v => finite(v));
        const r = finite(own) ? own : vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : 0;
        return Math.max(0, Math.min(1, 1 - r));
      };
      // 기간 차질량이 그 나라 그 연료 소비의 몇 %인가 (석탄·가스만)
      const useShare = (iso, segId, q) => {
        const fuel = engine.FUEL_OF[segId];
        const d = fuel && demandPjOf(balance, consumption, iso, fuel);
        const v = d ? engine.consumptionShare({ q, segId, days: impactState.days, demandPj: d.pj, demandT: d.t }) : null;
        if (v === null) return null;
        // 연간 수입이 자국 소비보다 20% 넘게 많으면 중계·가공 수출국(로테르담 석탄, 싱가포르 정제 등): 소비 대비가 뜻이 없다.
        // 석유는 원유+석유제품 수입을 합쳐 본다.
        const sameFuel = Object.keys(engine.FUEL_OF).filter(k => engine.FUEL_OF[k] === fuel);
        const annualImport = sameFuel.reduce((a, k) => a + (engine.consumptionShare({ q: model.flows.import[iso]?.[k]?.total || 0, segId: k, days: 365, demandPj: d.pj, demandT: d.t }) || 0), 0);
        // 석유는 원유를 들여와 정제해 다시 내보내는 나라(한국·싱가포르 등)가 많아, 2배까지는 %를 보이되 '정제 수출 포함'을 붙인다.
        const transit = annualImport > (fuel === 'oil' ? 2 : 1.2);
        const refiner = fuel === 'oil' && !transit && annualImport > 1.2;
        return { share: v, transit, refiner, fuel: FUEL_KO[fuel] || fuel, year: d.year, src: d.src };
      };
      const vias = () => impactState.corridors.map(id => asArray(bulk?.corridors).find(c => c.id === id)?.via_ko
        || asArray(container?.closures).find(c => c.id === id)?.via_ko).filter(Boolean);
      const fmtQ = (q, unit) => unit === 'usd' ? formatUsdShort(q) : formatMt(q);
      const name = iso => model.names[iso] || iso;
      const pct = v => formatPct(v * 100, v > 0 && v < 0.01 ? 1 : 0);
      const isos = Object.keys(model.flows.import).filter(iso => model.names[iso]).sort((a, b) => name(a).localeCompare(name(b), 'ko'));
      if (!isos.includes(impactState.iso)) impactState.iso = isos.includes('CHN') ? 'CHN' : isos[0];

      const evidenceCard = p => {
        if (p.kind === 'assumed') return `<p class="shipping-note" style="margin:6px 0 0">실제 사례가 아닌 가정입니다. 기간과 강도를 직접 바꿔 보세요.</p>`;
        const jwc = p.jwc_area && asArray(insurance?.jwc?.areas).find(a => a.id === p.jwc_area);
        const rows = p.evidence.map(c => `<li><strong>${escapeHtml(corridorName(c.id))}</strong> ${escapeHtml(c.event_window.join('~'))} · 평소(${escapeHtml(c.baseline_window.join('~'))}) 대비
          ${['container', 'dry_bulk', 'tanker'].map(ship => `${SHIP_KO[ship]} <strong>${finite(c.ratio?.[ship]) ? pct(c.ratio[ship]) : '—'}</strong>`).join(' · ')}</li>`).join('');
        return `<div class="impact-evidence">
          <span class="impact-kind is-${p.kind}">${KIND_KO[p.kind]}</span> ${escapeHtml(p.note_ko || '')}
          ${jwc ? `<p style="margin:6px 0 0">해상보험: 런던 보험시장 전쟁위험 지정 해역 <strong>${escapeHtml(jwc.name_ko)}</strong>${jwc.listed_since ? `(${escapeHtml(String(jwc.listed_since))}년부터)` : ''} — ${escapeHtml(insurance.jwc.circular || '')} ${escapeHtml(insurance.jwc.circular_date || '')} 기준 지정 중. 지정된 뒤 실제 통항은 아래와 같습니다.</p>` : ''}
          <ul class="impact-list">${rows || '<li>관측 자료를 아직 받지 못했습니다.</li>'}</ul>
          <small style="color:#94a3b8">IMF PortWatch 하루 추정 교역톤(선종별) 기준. 시나리오 강도 = 1 − 이 비율.</small></div>`;
      };

      const viewToggle = () => `<div class="shipping-observed-type-controls shipping-sim-row" role="group" aria-label="보는 기준" style="margin-bottom:8px">
          <button type="button" data-impact-view="corridor" aria-pressed="${impactState.view !== 'route'}">해협 기준</button>
          <button type="button" data-impact-view="route" aria-pressed="${impactState.view === 'route'}">항로 기준</button></div>`;
      const bindToggle = () => mount.querySelectorAll('[data-impact-view]').forEach(b => b.addEventListener('click', () => {
        impactState.view = b.dataset.impactView;
        (impactState.view === 'route' ? drawRoute : draw)();
      }));
      // ---- 항로 기준: 항로 하나를 고르면 지나는 해협마다 실제 사건 시나리오를 적용해 본다.
      const ROUTE_PICKS = [
        ['lpg', 'USA', 'JPN', '미국 → 일본 LPG'], ['lng', 'USA', 'KOR', '미국 → 한국 LNG'], ['grain', 'USA', 'CHN', '미국 → 중국 곡물'],
        ['crude', 'SAU', 'KOR', '사우디 → 한국 원유'], ['lng', 'QAT', 'IND', '카타르 → 인도 LNG'], ['coal', 'AUS', 'NLD', '호주 → 네덜란드 석탄'],
        [engine.CONTAINER, 'CHN', 'DEU', '중국 → 독일 컨테이너'], [engine.CONTAINER, 'KOR', 'USA', '한국 → 미국 컨테이너'],
        ['grain', 'UKR', 'EGY', '우크라이나 → 이집트 곡물'], ['iron_ore', 'BRA', 'CHN', '브라질 → 중국 철광석']
      ].filter(([seg, o, d]) => asArray(model.records).some(r => r.seg === seg && r.origin === o && r.dest === d));
      if (!impactState.route) impactState.route = ROUTE_PICKS[0] ? ROUTE_PICKS[0].slice(0, 3) : null;
      const CLASS_KO = Object.fromEntries(asArray(bulk?.classes).map(c => [c.id, c.class_ko]));
      const drawRoute = () => {
        const [seg, origin, dest] = impactState.route || [];
        const segObj = model.segments.find(s => s.id === seg);
        const recs = asArray(model.records).filter(r => r.seg === seg);
        const origins = [...new Set(recs.map(r => r.origin))].sort((a, b) => name(a).localeCompare(name(b), 'ko'));
        const dests = [...new Set(recs.filter(r => r.origin === origin).map(r => r.dest))].sort((a, b) => name(a).localeCompare(name(b), 'ko'));
        const rv = segObj ? engine.routeView(model, { seg, origin, dest }) : null;
        const ship = segObj ? SHIP_OF_SEG(segObj) : null;
        // 해협을 항로 순서(출발 → 도착)로: 가장 큰 구간의 경로에서 해협 위치에 가장 가까운 점의 순번.
        if (rv && rv.legs.length) {
          const main = [...rv.legs].sort((a, b) => b.q - a.q)[0];
          const path = asArray(main.lane.path);
          const forward = String(main.lane.a).split('_')[0] === origin;
          const at = id => {
            const pt = cpPoint(data, id)?.coordinates;
            if (!pt || !path.length) return 0;
            let best = 0, bestD = Infinity;
            path.forEach(([lon, lat], i) => { const dl = Math.abs(((lon - pt[0] + 540) % 360) - 180); const d = dl * dl + (lat - pt[1]) ** 2; if (d < bestD) { bestD = d; best = i; } });
            return forward ? best : path.length - best;
          };
          rv.corridors.sort((a, b) => at(a.id) - at(b.id));
        }
        const rows = !rv ? '' : rv.corridors.map(c => {
          const scen = impactPresets(c.id, regimes).map(q => {
            const ratio = q.ratio?.[ship];
            const loss = q.ratio ? Math.max(0, Math.min(1, 1 - (finite(ratio) ? ratio : 1))) : 1;
            const hit = rv.total * c.share * loss * q.days / 365;
            const stranded = c.stranded_share >= 0.5;
            const kn = segObj.unit === 'usd' ? 16 : 13;
            const effect = stranded
              ? `<strong style="color:#f87171">${fmtQ(hit, segObj.unit)} 끊김</strong>`
              : `${fmtQ(hit, segObj.unit)} 우회${finite(c.avg_extra_nm) ? ` · 편도 +${formatNumber(c.avg_extra_nm)}해리(+${formatNumber(c.avg_extra_nm / (kn * 24), 1)}일)` : ''}`;
            return `<li><span class="impact-kind is-${q.kind}">${KIND_KO[q.kind]}</span> ${escapeHtml(q.name_ko)} · ${q.days}일 · ${escapeHtml(SHIP_KO[ship])} 통항 −${formatPct(loss * 100)} → ${effect}</li>`;
          }).join('');
          return `<div class="impact-route-cp">
            <div><strong>${escapeHtml(corridorName(c.id))}</strong> <small style="color:#94a3b8">이 항로 물량의 ${pct(c.share)} 통과 · 막히면 ${c.stranded_share >= 0.5 ? '바다로 돌아갈 길 없음' : escapeHtml(asArray(bulk?.corridors).find(x => x.id === c.id)?.via_ko || asArray(container?.closures).find(x => x.id === c.id)?.via_ko || '우회')}</small></div>
            <ul class="impact-list">${scen}</ul></div>`;
        }).join('');
        const lanes = !rv ? [] : [...new Map(rv.legs.map(r => [r.key, r])).values()];
        const maxQ = Math.max(1, ...lanes.map(r => rv.legs.filter(x => x.key === r.key).reduce((a, x) => a + x.q, 0)));
        const pins = !rv ? [] : rv.corridors.map(c => cpPoint(data, c.id)).filter(pt => pt?.coordinates);
        const mapHtml = !lanes.length ? '' : `<div class="cascade-map-wrap" style="margin:10px 0"><svg viewBox="0 0 ${GMAP.W} ${GMAP.H}" class="cascade-map-svg" role="img" aria-label="항로 지도">
            <rect width="${GMAP.W}" height="${GMAP.H}" fill="#0b1220" />
            <path d="${gLand(geo)}" fill="#1e293b" stroke="#334155" stroke-width="0.4" />
            ${lanes.map(r => { const q = rv.legs.filter(x => x.key === r.key).reduce((a, x) => a + x.q, 0); return gPathWrapped(r.lane.path, `fill="none" stroke="${segObj.color}" stroke-width="${(1.5 + 5 * Math.sqrt(q / maxQ)).toFixed(1)}" stroke-linecap="round" opacity="0.85"`, `<title>${escapeHtml(`${r.lane.a} ↔ ${r.lane.b}${r.cls ? ` · ${CLASS_KO[r.cls] || r.cls}` : ''} · ${fmtQ(q, segObj.unit)}/년`)}</title>`); }).join('')}
            ${pins.map(pt => { const [px, py] = [gX(gWrap(pt.coordinates[0])), gY(pt.coordinates[1])]; return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="8" fill="none" stroke="#f87171" stroke-width="2" /><text x="${(px + 11).toFixed(1)}" y="${(py - 7).toFixed(1)}" class="cascade-lane-label is-closed">${escapeHtml(pt.name_ko || pt.id)}</text>`; }).join('')}
          </svg></div>`;
        mount.innerHTML = panel('IMPACTED CARGO', '영향 화물·수입국', `
          ${viewToggle()}
          <div class="shipping-sim-row impact-route-picks" role="group" aria-label="대표 항로">
            ${ROUTE_PICKS.map(([s1, o, d, label]) => `<button type="button" class="shipping-chip" data-route-pick="${s1}|${o}|${d}" aria-pressed="${s1 === seg && o === origin && d === dest}">${escapeHtml(label)}</button>`).join('')}
          </div>
          <div class="impact-controls">
            <label>화물
              <select class="shipping-select" data-route-seg>${model.segments.map(s1 => `<option value="${s1.id}"${s1.id === seg ? ' selected' : ''}>${escapeHtml(s1.name_ko)}</option>`).join('')}</select></label>
            <label>출발
              <select class="shipping-select" data-route-origin>${origins.map(i => `<option value="${i}"${i === origin ? ' selected' : ''}>${escapeHtml(name(i))}</option>`).join('')}</select></label>
            <label>도착
              <select class="shipping-select" data-route-dest>${dests.map(i => `<option value="${i}"${i === dest ? ' selected' : ''}>${escapeHtml(name(i))}</option>`).join('')}</select></label>
          </div>
          ${!rv || !rv.total ? '<p class="shipping-empty">이 조합의 바닷길 교역이 모델에 없습니다.</p>' : `
          <div class="shipping-callout"><strong>${escapeHtml(name(origin))} → ${escapeHtml(name(dest))} ${escapeHtml(segObj.name_ko)}</strong> 연 ${fmtQ(rv.total, segObj.unit)}
            ${rv.classes.length ? ` · ${rv.classes.map(c => `${escapeHtml(CLASS_KO[c.cls] || c.cls)} ${pct(c.share)}`).join(', ')}` : ''}
            · 지나는 해협 ${rv.corridors.length ? rv.corridors.map(c => escapeHtml(corridorName(c.id))).join(' · ') : '없음 (해협을 지나지 않음)'}</div>
          ${mapHtml}
          ${rows || '<p class="shipping-note">이 항로는 막힐 수 있는 해협을 지나지 않습니다.</p>'}
          <p class="shipping-note">해협마다 그 해협의 실제 사건 기간·선종별 통항 감소(PortWatch 관측)를 이 항로 물량에 그대로 적용했습니다. 우회 일수는 ${segObj.unit === 'usd' ? '16' : '13'}노트 편도 기준입니다. 같은 사건이 여러 해협을 함께 막으면(홍해) 해협마다 따로 나오지만 실제로는 한 번만 겪습니다.</p>`}`);
        bindToggle();
        mount.querySelectorAll('[data-route-pick]').forEach(b => b.addEventListener('click', () => { impactState.route = b.dataset.routePick.split('|'); drawRoute(); }));
        mount.querySelector('[data-route-seg]')?.addEventListener('change', e => {
          const s1 = e.target.value;
          const best = asArray(model.records).filter(r => r.seg === s1).sort((a, b) => b.q - a.q)[0];
          impactState.route = best ? [s1, best.origin, best.dest] : [s1, null, null];
          drawRoute();
        });
        mount.querySelector('[data-route-origin]')?.addEventListener('change', e => {
          const o = e.target.value;
          const best = asArray(model.records).filter(r => r.seg === seg && r.origin === o).sort((a, b) => b.q - a.q)[0];
          impactState.route = [seg, o, best?.dest || null];
          drawRoute();
        });
        mount.querySelector('[data-route-dest]')?.addEventListener('change', e => { impactState.route = [seg, origin, e.target.value]; drawRoute(); });
      };
      const draw = () => {
        const p = preset();
        const r = engine.eventImpact(model, { corridors: impactState.corridors, days: impactState.days, intensity: intensityOf, iso: impactState.iso });
        const segs = r.segments.filter(s => s.annual_q >= EXPO_MIN[s.segment.unit] / 10);
        const sumBy = (unit, key) => segs.filter(s => s.segment.unit === unit).reduce((a, s) => a + s[key], 0);
        const cutT = sumBy('t', 'cut_q'), delT = sumBy('t', 'delayed_q');
        const cutUsd = sumBy('usd', 'cut_q'), delUsd = sumBy('usd', 'delayed_q');
        const strength = impactState.mode === 'observed'
          ? `관측 강도(${['container', 'dry_bulk', 'tanker'].map(ship => finite(p.ratio?.[ship]) ? `${{ container: '컨테이너', dry_bulk: '건화물', tanker: '탱커' }[ship]} −${formatPct((1 - Math.min(1, p.ratio[ship])) * 100)}` : null).filter(Boolean).join(' · ')})`
          : `통항 −${formatPct(Number(impactState.mode) * 100)}`;
        const where = impactState.corridors.map(corridorName).join('+');
        const period = `${impactState.days}일`;
        const rows = segs.map(s => {
          const imps = s.importers.filter(i => i.total >= EXPO_MIN[s.segment.unit] && i.share >= 0.01).slice(0, 3);
          const exps = s.exporters.filter(i => i.total >= EXPO_MIN[s.segment.unit] && i.cut > i.delayed && i.share > 0.5).slice(0, 2);
          return `<tr>
            <td><i class="mix-dot" style="background:${s.segment.color}"></i>${escapeHtml(s.segment.name_ko)}</td>
            <td style="text-align:right;color:#94a3b8">${fmtQ(s.annual_q, s.segment.unit)}</td>
            <td style="text-align:right;color:#94a3b8">${pct(s.intensity)}</td>
            <td style="text-align:right;font-weight:600;color:${s.cut_q > 0 ? '#f87171' : '#64748b'}">${s.cut_q > 0 ? fmtQ(s.cut_q, s.segment.unit) : '—'}</td>
            <td style="text-align:right">${s.delayed_q > 0 ? `${fmtQ(s.delayed_q, s.segment.unit)}${finite(s.extra_days) ? ` <small style="color:#94a3b8">+${formatNumber(s.extra_days, 1)}일</small>` : ''}` : '—'}</td>
            <td style="color:#cbd5e1">${imps.map(i => `${escapeHtml(i.name_ko)} ${pct(i.share)}`).join(', ') || '—'}</td>
            <td style="color:#94a3b8">${exps.map(i => escapeHtml(i.name_ko)).join(', ') || '—'}</td>
          </tr>`;
        }).join('');

        // 지도: 막힌 해협을 지나는 항로. 우회로 없는 항로는 빨간 실선, 돌아가는 항로는 주황 점선.
        const layerUnit = impactState.layer === 'usd' && segs.some(s => s.segment.unit === 'usd') ? 'usd'
          : segs.some(s => s.segment.unit === 't') ? 't' : 'usd';
        const mapLanes = r.lanes.filter(l => l.unit === layerUnit).slice(0, 40);
        const maxLane = Math.max(1, ...mapLanes.map(l => l.q));
        const segName = id => model.segments.find(x => x.id === id)?.name_ko || id;
        const pins = impactState.corridors.map(id => cpPoint(data, id)).filter(pt => pt?.coordinates);
        const laneSvg = mapLanes.map(l => {
          const top = Object.entries(l.top).sort((a, b) => b[1] - a[1])[0]?.[0];
          const nm = Math.max(0, ...impactState.corridors.map(c => l.lane.closure_detours?.[c]?.extra_nm || 0));
          return gPathWrapped(l.lane.path, `fill="none" stroke="${l.cut ? '#ef4444' : '#f59e0b'}" stroke-width="${(0.8 + 6 * Math.sqrt(l.q / maxLane)).toFixed(1)}" stroke-linecap="round" ${l.cut ? '' : 'stroke-dasharray="6 5"'} opacity="${l.cut ? 0.8 : 0.7}"`,
            `<title>${escapeHtml(`${l.lane.a} ↔ ${l.lane.b} · ${segName(top)} 등 ${fmtQ(l.q, layerUnit)}/년 · ${l.cut ? '우회로 없음' : `우회 +${formatNumber(nm)}해리`}`)}</title>`);
        }).join('');
        const pinSvg = pins.map((pt, i) => {
          const [px, py] = [gX(gWrap(pt.coordinates[0])), gY(pt.coordinates[1])];
          return `<g transform="translate(${px.toFixed(1)},${py.toFixed(1)})"><circle r="11" fill="#0b1220" stroke="#f87171" stroke-width="2.5" /><path d="M-5,-5L5,5M5,-5L-5,5" stroke="#f87171" stroke-width="2.5" /></g>
            <text x="${(px + 15).toFixed(1)}" y="${(py - 10 + i * 22).toFixed(1)}" class="cascade-lane-label is-closed">${escapeHtml(pt.name_ko || pt.id)}</text>`;
        }).join('');
        const mapHtml = !mapLanes.length ? '' : `
          <div class="shipping-sim-row impact-map-head">
            <div class="shipping-observed-type-controls" role="group" aria-label="지도 화물">
              ${segs.some(s => s.segment.unit === 't') ? `<button type="button" data-impact-layer="t" aria-pressed="${layerUnit === 't'}">벌크 항로</button>` : ''}
              ${segs.some(s => s.segment.unit === 'usd') ? `<button type="button" data-impact-layer="usd" aria-pressed="${layerUnit === 'usd'}">컨테이너 항로</button>` : ''}
            </div>
            ${vias().length ? `<span class="impact-via">막히면: ${escapeHtml([...new Set(vias())].join(' / '))}</span>` : ''}
          </div>
          <div class="cascade-map-wrap"><svg viewBox="0 0 ${GMAP.W} ${GMAP.H}" class="cascade-map-svg" role="img" aria-label="${escapeHtml(where)} 봉쇄 시 영향 항로">
            <rect width="${GMAP.W}" height="${GMAP.H}" fill="#0b1220" />
            <path d="${gLand(geo)}" fill="#1e293b" stroke="#334155" stroke-width="0.4" />
            ${laneSvg}${pinSvg}
          </svg></div>
          <div class="mix-legend"><span><i style="background:#ef4444"></i>끊기는 항로 (바다로 돌아갈 길 없음)</span><span><i style="background:#f59e0b"></i>돌아가는 항로 (점선, 원래 경로)</span><span>굵기 = 연간 물량, 상위 ${mapLanes.length}개</span></div>`;

        // 막대: 수입국별 기간 차질. 끊기는 화물이 있으면 끊김, 없으면 우회·지연량으로.
        const barUnit = layerUnit;
        const barSegs = segs.filter(s => s.segment.unit === barUnit);
        const useCut = barSegs.some(s => s.cut_q > 0);
        const byCountry = new Map();
        barSegs.forEach(s => s.importers.forEach(i => {
          const val = useCut ? i.cut : i.delayed;
          if (!(val > 0)) return;
          const row = byCountry.get(i.iso3) || { iso3: i.iso3, name_ko: i.name_ko, total: 0, parts: [] };
          row.total += val;
          row.parts.push({ seg: s.segment, val, importShare: i.total > 0 ? val / (i.total * r.factor) : null, use: useShare(i.iso3, s.segment.id, val) });
          byCountry.set(i.iso3, row);
        }));
        const bars = [...byCountry.values()].sort((a, b) => b.total - a.total).slice(0, 10);
        // 수입 대비: 막대에 든 품목들의 그 나라 기간 수입 합계 대비
        bars.forEach(b => {
          const imports = b.parts.reduce((a, q) => a + (model.flows.import[b.iso3]?.[q.seg.id]?.total || 0), 0) * r.factor;
          b.importShare = imports > 0 ? b.total / imports : null;
          // 같은 연료(원유+석유제품 → 석유)는 합쳐서 한 번만. 0.5% 미만은 막대 옆에서 생략(툴팁에는 남음)
          const byFuel = new Map();
          b.parts.filter(q => q.use).forEach(q => {
            const u = byFuel.get(q.use.fuel) || { ...q.use, share: 0 };
            u.share += q.use.share;
            u.transit = u.transit || q.use.transit;
            u.refiner = u.refiner || q.use.refiner;
            byFuel.set(q.use.fuel, u);
          });
          b.uses = [...byFuel.values()].filter(u => u.transit || u.share >= 0.005).map(use => ({ use }));
        });
        const late = useCut ? '' : ' 지연';   // 우회 시나리오: 잃는 게 아니라 늦게 오는 몫
        const useTxt = u => u.transit ? `${u.fuel} 중계·재수출` : `${u.fuel} 소비 ${pct(u.share)}${late}${u.refiner ? '*' : ''}`;
        const shareTxt = q => `${escapeHtml(q.seg.name_ko)} ${fmtQ(q.val, barUnit)}${q.importShare !== null ? ` · 수입의 ${pct(q.importShare)}` : ''}${q.use ? ` · ${q.use.transit ? `${q.use.fuel} 중계·재수출(수입이 소비보다 많음)` : `${q.use.fuel} 소비의 ${pct(q.use.share)}${q.use.refiner ? ' (정제 수출분 포함)' : ''}`}` : ''}`;
        const maxBar = Math.max(1, ...bars.map(b => b.total));
        const barHtml = !bars.length ? '' : `
          <h3 class="expo-h">${useCut ? '수입이 끊기는 양' : '돌아오느라 늦어지는 수입'} · 상위 ${bars.length}개국 (${barUnit === 'usd' ? '컨테이너' : '벌크'}, ${period})</h3>
          <div class="impact-bars">${bars.map(b => `
            <div class="impact-bar-row${b.iso3 === impactState.iso ? ' is-mine' : ''}">
              <span class="impact-bar-name">${escapeHtml(b.name_ko)}</span>
              <div class="impact-bar-track">${b.parts.sort((x, y) => y.val - x.val).map(q => `<i style="width:${(q.val / maxBar * 100).toFixed(2)}%;background:${q.seg.color}" title="${shareTxt(q)}"></i>`).join('')}</div>
              <span class="impact-bar-val">${fmtQ(b.total, barUnit)}</span>
              <span class="impact-bar-share">${b.importShare !== null ? `수입의 ${pct(b.importShare)}${late}` : ''}${b.uses.map(q => `<em${q.use.transit ? ' class="is-transit"' : ''}>${escapeHtml(useTxt(q.use))}</em>`).join('')}</span>
            </div>`).join('')}</div>
          <p class="shipping-note" style="margin:4px 0 0">수입의 % = 막대에 든 품목들의 그 나라 같은 기간 수입량 대비('지연'이 붙으면 잃는 양이 아니라 돌아오느라 늦게 도착하는 양). 소비의 % = 그 나라 연간 소비 대비. 석탄·가스·원유·석유제품은 열량(LNG 49.2·석탄 25·원유 42.7·석유제품 43 GJ/t)으로 환산해 1차 에너지 소비와 비교하고(원유·석유제품은 석유 소비 하나와 비교), 곡물은 밀·옥수수·대두 국내 소비(t)와 비교합니다. 소비량은 석탄·가스는 에너지 수급 전망(${escapeHtml(`${Object.keys(balance?.regions || {}).length}개 경제권`)})을 먼저 쓰고, 나머지는 Energy Institute 통계(${escapeHtml(consumption?.latest_year || '—')}년, Our World in Data 재배포), 곡물은 미국 농무부 PSD${consumption?.sources?.grain?.status === 'ok' || consumption?.sources?.grain?.status === 'previous' ? '' : '(아직 수집 전)'}입니다. USDA는 EU를 한 덩어리로 집계해 EU 회원국 곡물은 없습니다. 수입이 소비보다 20% 넘게 많은 나라(재수출)는 '중계·재수출'로 표시합니다. 석유는 원유를 정제해 수출하는 나라가 많아 2배까지는 %를 보이고 '*'(정제 수출분 포함, 국내 영향은 이보다 작음)을 붙입니다. LPG·철광석·보크사이트는 나라별 소비 자료가 없어 수입 대비만 표시합니다. 막대에 마우스를 올리면 품목별로 나옵니다.</p>
          <div class="mix-legend">${barSegs.filter(s => bars.some(b => b.parts.some(q => q.seg.id === s.segment.id))).map(s => `<span><i style="background:${s.segment.color}"></i>${escapeHtml(s.segment.name_ko)}</span>`).join('')}</div>`;

        const mine = r.country.filter(x => (x.cut_q > 0 && x.cut_share >= 0.001) || (x.delayed_q > 0 && x.share >= 0.001));
        const mineText = !mine.length ? `${escapeHtml(name(impactState.iso))}의 수입은 ${escapeHtml(where)}을 거의 지나지 않습니다.`
          : mine.map(x => x.cut_q > 0
            ? `<li><strong>${escapeHtml(x.segment.name_ko)}</strong> 수입의 ${pct(x.cut_share)}가 끊김${(u => !u ? '' : u.transit ? ` (${u.fuel} 중계·재수출국)` : ` (${u.fuel} 소비의 ${pct(u.share)}${u.refiner ? ', 정제 수출분 포함' : ''})`)(useShare(impactState.iso, x.segment.id, x.cut_q))} → ${period} 동안 <strong style="color:#f87171">${fmtQ(x.cut_q, x.segment.unit)}</strong> 차질 (하루 ${x.segment.unit === 'usd' && x.per_day_cut < 1e6 ? '$1M 미만' : fmtQ(x.per_day_cut, x.segment.unit)})</li>`
            : `<li><strong>${escapeHtml(x.segment.name_ko)}</strong> 수입의 ${pct(x.share)}가 이 길을 씀${(u => !u ? '' : u.transit ? ` (${u.fuel} 중계·재수출국)` : ` (${u.fuel} 소비의 ${pct(u.share)} 지연${u.refiner ? ', 정제 수출분 포함' : ''})`)(useShare(impactState.iso, x.segment.id, x.delayed_q))} → ${period} 동안 ${fmtQ(x.delayed_q, x.segment.unit)}이 ${finite(x.avg_extra_nm) ? `평균 +${formatNumber(x.avg_extra_nm)}해리(편도 +${formatNumber(x.avg_extra_nm / ((x.segment.unit === 'usd' ? 16 : 13) * 24), 1)}일)` : '우회해'} 늦게 도착</li>`).join('');
        const others = model.corridors.filter(c => c.id !== chokepointId);
        mount.innerHTML = panel('IMPACTED CARGO', '영향 화물·수입국', `
          ${viewToggle()}
          <p class="shipping-panel-kicker shipping-sim-caption">시나리오</p>
          <div class="shipping-observed-type-controls shipping-sim-row impact-presets" role="group" aria-label="시나리오">
            ${presets.map(q => `<button type="button" data-impact-preset="${escapeHtml(q.id)}" aria-pressed="${q.id === impactState.preset}"><span class="impact-kind is-${q.kind}">${KIND_KO[q.kind]}</span> ${escapeHtml(q.name_ko)}</button>`).join('')}
          </div>
          ${evidenceCard(p)}
          <div class="impact-controls">
            <label>기간
              <select class="shipping-select" data-impact-days>${[...new Set([...IMPACT_DAY_CHOICES, impactState.days])].sort((a, b) => a - b).map(d => `<option value="${d}"${d === impactState.days ? ' selected' : ''}>${d}일</option>`).join('')}</select></label>
            <label>강도
              <select class="shipping-select" data-impact-mode>${[...(p.ratio ? [['observed', '관측값 (선종별)']] : []), ...[1, 0.75, 0.5, 0.25, 0.1].map(v => [String(v), `통항 −${v * 100}%`])].map(([v, l]) => `<option value="${v}"${String(impactState.mode) === v ? ' selected' : ''}>${l}</option>`).join('')}</select></label>
            <label>나라
              <select class="shipping-select" data-impact-iso>${isos.map(iso => `<option value="${iso}"${iso === impactState.iso ? ' selected' : ''}>${escapeHtml(name(iso))}</option>`).join('')}</select></label>
          </div>
          <div class="shipping-sim-row impact-also" role="group" aria-label="함께 막을 해협">
            <span class="shipping-panel-kicker">함께 막기</span>
            ${others.map(c => `<label><input type="checkbox" data-impact-also="${escapeHtml(c.id)}"${impactState.corridors.includes(c.id) ? ' checked' : ''}> ${escapeHtml(c.name_ko)}</label>`).join('')}
          </div>
          <div class="shipping-callout"><strong>${escapeHtml(name(impactState.iso))}</strong> · ${escapeHtml(where)} · ${period} · ${escapeHtml(strength)}
            ${mine.length ? `<ul class="impact-list">${mineText}</ul>` : `<p style="margin:6px 0 0">${mineText}</p>`}</div>
          <div class="shipping-kpi-grid scenario-kpis">
            ${kpi(`끊기는 벌크 (${period})`, cutT > 0 ? formatMt(cutT) : '없음', cutT > 0 ? '우회로 없는 선적·도착분' : '바다로 돌아갈 길이 있습니다')}
            ${kpi(`늦어지는 벌크 (${period})`, delT > 0 ? formatMt(delT) : '없음', '다른 바닷길로 우회')}
            ${kpi(`컨테이너 화물 (${period})`, cutUsd + delUsd > 0 ? formatUsdShort(cutUsd + delUsd) : '없음', cutUsd > 0 ? `그중 끊김 ${formatUsdShort(cutUsd)}` : '모두 우회')}
          </div>
          ${mapHtml}
          ${barHtml}
          ${table(['품목', { label: '연간 통과', align: 'right' }, { label: '강도', align: 'right' }, { label: '끊김', align: 'right' }, { label: '우회·지연', align: 'right' }, '가장 크게 기대는 수입국', '막히는 수출국'], rows)}
          <p class="shipping-note">연간 국가 쌍 교역(UN Comtrade ${escapeHtml(asArray(bulk?.years).join('·') || '')}, 컨테이너는 연환산)을 1년에 고르게 나눠 기간과 강도를 곱한 값입니다.
            여러 해협을 함께 막으면 한 항로는 한 번만 셉니다(하나라도 우회로가 없으면 끊김, 아니면 가장 긴 우회).
            비축유·LNG 재고, 계절성, 해협을 피하는 파이프라인(사우디 동서 파이프라인, UAE 하브샨–푸자이라 등)은 넣지 않아 '끊김'은 상한입니다.
            우회 일수는 벌크 13노트·컨테이너 16노트 편도 기준. 항만이 해협 안쪽인 나라는 수입국 순위에서 뺐고 수출국 칸에 나옵니다.
            <button type="button" class="shipping-link-button" data-impact-expo>해협 노출도에서 나라별로 보기 →</button></p>`);
        bindToggle();
        mount.querySelectorAll('[data-impact-preset]').forEach(b => b.addEventListener('click', () => {
          const q = presets.find(x => x.id === b.dataset.impactPreset);
          Object.assign(impactState, { preset: q.id, days: q.days, mode: q.ratio ? 'observed' : 1, corridors: [...q.corridors] });
          draw();
        }));
        mount.querySelectorAll('[data-impact-also]').forEach(b => b.addEventListener('change', () => {
          const id = b.dataset.impactAlso;
          impactState.corridors = b.checked ? [...new Set([...impactState.corridors, id])] : impactState.corridors.filter(c => c !== id || c === chokepointId);
          draw();
        }));
        mount.querySelectorAll('[data-impact-layer]').forEach(b => b.addEventListener('click', () => { impactState.layer = b.dataset.impactLayer; draw(); }));
        mount.querySelector('[data-impact-days]').addEventListener('change', e => { impactState.days = Number(e.target.value); draw(); });
        mount.querySelector('[data-impact-mode]').addEventListener('change', e => { impactState.mode = e.target.value === 'observed' ? 'observed' : Number(e.target.value); draw(); });
        mount.querySelector('[data-impact-iso]').addEventListener('change', e => { impactState.iso = e.target.value; draw(); });
        mount.querySelector('[data-impact-expo]').addEventListener('click', () => {
          Object.assign(expoState, { mode: 'country', dir: 'import', iso: impactState.iso, cell: null });
          document.querySelector('.dropdown a[data-target="shipping_exposure"]')?.click();
        });
      };
      (impactState.view === 'route' ? drawRoute : draw)();
    }).catch(error => {
      console.error('impact failed', error);
      if (mount.isConnected) mount.innerHTML = '<p class="shipping-empty">영향 화물을 계산하지 못했습니다.</p>';
    });
  };

  // ------------------------------------------------------- 그림자 선대
  // 그림자 선대를 조사하는 기관들의 공개 자료를 수치로(shadow_fleet_v1.json, 매주 Actions 갱신).
  // 색: 검증한 4색(다크 표면 #0b1220에서 밝기·색약 대비 통과) + 기타 회색. 엔티티별 고정.
  const SF_COLORS = { a: '#0ea5e9', b: '#d97706', c: '#8b5cf6', d: '#10b981', other: '#64748b' };
  const SF_PROGRAM = [['russia', '러시아', SF_COLORS.a], ['iran', '이란', SF_COLORS.b], ['venezuela', '베네수엘라', SF_COLORS.c], ['north_korea', '북한', SF_COLORS.d], ['terrorism', '테러 지원', SF_COLORS.other], ['other', '기타', '#475569']];
  const SF_DEST = [['IN', '인도', SF_COLORS.a], ['CN', '중국', SF_COLORS.b], ['TR', '튀르키예', SF_COLORS.c]];
  const SF_DEST_EXTRA = [SF_COLORS.d, '#e11d48'];   // 인도·중국·튀르키예가 아닌 상위 도착국
  const SF_CARGO = [['crude_oil', '원유 (해상)'], ['pipeline_oil', '원유 (파이프라인)'], ['oil_products', '석유제품'], ['coal', '석탄'], ['lng', 'LNG'], ['natural_gas', '가스 (파이프라인)']];
  const SF_COUNTRIES = [['russia', '러시아', 'RUS'], ['iran', '이란', 'IRN'], ['venezuela', '베네수엘라', 'VEN'], ['north_korea', '북한', 'PRK']];
  const SF_AUTH_KO = { US: '미국', EU: 'EU', UK: '영국', Canada: '캐나다', Australia: '호주', Switzerland: '스위스', UN: '유엔' };
  let sfCountry = 'russia';
  let sfCargo = 'crude_oil';
  const loadShadow = lazyJson('/public/data/shadow_fleet_v1.json');
  const loadSts = lazyJson('/public/data/sts_activity_v1.json');
  const loadHot = lazyJson('/public/data/shadow_hotspots_v1.json');
  const loadHotAuto = lazyJson('/public/data/shadow_hotspots_auto_v1.json');
  const loadOriginFlows = lazyJson('/public/data/shadow_origin_flows_v1.json');
  const loadOriginReports = lazyJson('/public/data/shadow_origin_reports_v1.json');
  const SF_ORIGIN = { RUS: SF_COLORS.a, IRN: SF_COLORS.b, VEN: SF_COLORS.c, PRK: SF_COLORS.d };
  const SF_STATUS_CLASS = { active: 'is-closure', mixed: 'is-restriction', shrinking: 'is-restriction' };
  const SF_SIGNAL_KO = { sanctioned: '제재 선박', invalid_imo: 'IMO 번호 오류', shadow_flag: '그림자 선대 단골 국적', new_identity: '최근 2년 새 신원', renamed_or_reflagged: '이름·국적 변경', no_registry: '등록부 기록 없음' };
  const SF_CLASS_KO = { cargo: '화물선', bunker: '급유선', carrier: '운반선', other_non_fishing: '기타 비어선', non_fishing: '비어선', passenger: '여객선', tug: '예인선', dive_vessel: '잠수지원선' };
  const SF_FLOW_COLOR = { arms: '#f87171', laundering: '#a3e635', default: '#fbbf24' };
  let sfHotCard = () => '';
  let sfHotVessels = () => '';
  // 해역 지도: 표시 = 해역(색 = 제재 대상국, 모양 = 종류), 선 = 출발 → 해역 → 도착(개략 경로).
  const sfHotMap = (hot, geo, selected, origin = '') => {
    const spots = asArray(hot?.hotspots);
    // 나라를 고르면 그 나라가 얽힌 해역만 그린다(흐름의 끝점은 전체에서 찾는다).
    const shown = origin ? spots.filter(h => asArray(h.origins).includes(origin)) : spots;
    const few = shown.length <= 5;
    const places = hot?.places || {};
    const lon0 = GMAP.lon0;
    const xy = c => [gfX(gfWrap(c[0], lon0), lon0), gY(c[1])];
    const pos = h => h.map_at || h.coordinates;
    const at = (h, key) => key === '@' ? pos(h) : (places[key]?.coordinates || (k => k && pos(k))(spots.find(x => x.id === key)));
    const nameAt = (h, key) => key === '@' ? h.name_ko : (places[key]?.name_ko || spots.find(x => x.id === key)?.name_ko || key);
    const color = h => SF_FLOW_COLOR[h.kinds.includes('arms') && h.kinds.length === 1 ? 'arms' : h.kinds[0]] || SF_FLOW_COLOR.default;
    const curve = (a, b) => {
      const [x1, y1] = xy(a), [x2, y2] = xy(b);
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, dx = x2 - x1, dy = y2 - y1;
      const k = 0.18;
      return `M${x1.toFixed(1)},${y1.toFixed(1)} Q${(mx - dy * k).toFixed(1)},${(my + dx * k).toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`;
    };
    const flowsOf = (h, on) => asArray(h.flows).map(f => {
      const a = at(h, f.from), b = at(h, f.to);
      if (!a || !b) return '';
      const c = color(h);
      const dash = f.basis === 'estimated' ? ' stroke-dasharray="5 4"' : f.basis === 'historical' ? ' stroke-dasharray="1.5 3"' : '';
      const tip = `${nameAt(h, f.from)} → ${nameAt(h, f.to)} · ${f.cargo_ko} (${hot.flow_basis?.[f.basis] || f.basis})${f.note_ko ? ` · ${f.note_ko}` : ''}`;
      return `<path d="${curve(a, b)}" fill="none" stroke="${c}" stroke-width="${on ? 2.2 : 0.8}" stroke-opacity="${on ? (f.basis === 'historical' ? 0.6 : 0.95) : few ? 0.6 : 0.22}"${dash}${on ? ` marker-end="url(#sf-arrow-${c.slice(1)})"` : ''}><title>${escapeHtml(tip)}</title></path>`;
    }).join('');
    const sel = spots.find(h => h.id === selected);
    // 고른 나라의 해역과 흐름이 들어오는 만큼만 확대한다(가로세로 비는 그대로).
    const view = (() => {
      const full = [0, 0, GMAP.W, GMAP.H];
      if (!origin && !sel) return full;
      const pts = (sel ? [sel] : shown).flatMap(h => [pos(h), ...asArray(h.flows).flatMap(f => [at(h, f.from), at(h, f.to)])]).filter(Boolean).map(xy);
      if (!pts.length) return full;
      const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
      const ratio = GMAP.W / GMAP.H;
      const w = Math.min(GMAP.W, Math.max(Math.max(...xs) - Math.min(...xs) + 180, (Math.max(...ys) - Math.min(...ys) + 90) * ratio, GMAP.W * 0.4));
      const h = w / ratio;
      const clamp = (v, max) => Math.max(0, Math.min(v, max));
      return [clamp((Math.max(...xs) + Math.min(...xs) - w) / 2, GMAP.W - w), clamp((Math.max(...ys) + Math.min(...ys) - h) / 2, GMAP.H - h), w, h];
    })();
    const endLabels = sel ? [...new Set(asArray(sel.flows).flatMap(f => [f.from, f.to]).filter(k => k !== '@'))].map(k => {
      const c = at(sel, k); if (!c) return '';
      const [x, y] = xy(c);
      const right = x < view[0] + view[2] - 190;
      return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.5" fill="#e2e8f0" /><text x="${(x + (right ? 5 : -5)).toFixed(1)}" y="${(y - 4).toFixed(1)}" text-anchor="${right ? 'start' : 'end'}" class="sf-map-label">${escapeHtml(nameAt(sel, k))}</text>`;
    }).join('') : '';
    const shape = (h, x, y, r) => {
      const k = h.kinds[0];
      if (k === 'arms') return `<path d="M${x},${y - r * 1.25}L${x + r * 1.25},${y}L${x},${y + r * 1.25}L${x - r * 1.25},${y}Z"`;
      if (k === 'laundering') return `<rect x="${x - r}" y="${y - r}" width="${r * 2}" height="${r * 2}" rx="1.5"`;
      return `<circle cx="${x}" cy="${y}" r="${r}"`;
    };
    const near = (h, x, y) => shown.some(o => { if (o === h) return false; const [ox, oy] = xy(pos(o)); return Math.abs(ox - x) < 70 && y - oy > 0 && y - oy < 48; });
    const marks = shown.map(h => {
      const [x, y] = xy(pos(h)).map(v => +v.toFixed(1));
      const on = h.id === selected;
      const fill = SF_ORIGIN[h.origins[0]] || '#64748b';
      const ring = h.origins[1] ? `<circle cx="${x}" cy="${y}" r="${on ? 11 : 8.5}" fill="none" stroke="${SF_ORIGIN[h.origins[1]] || '#64748b'}" stroke-width="1.5" />` : '';
      return `<g data-sf-hot-pick="${escapeHtml(h.id)}" class="sf-map-mark" tabindex="0" role="button" aria-label="${escapeHtml(h.name_ko)}">${ring}${shape(h, x, y, on ? 7.5 : 5.5)} fill="${fill}" stroke="${on ? '#f8fafc' : '#0b1220'}" stroke-width="${on ? 2 : 1.5}" /><circle cx="${x}" cy="${y}" r="13" fill="transparent" /><title>${escapeHtml(`${h.name_ko}\n${h.headline_ko}\n눌러서 카드·흐름 보기`)}</title></g>`
        + (on || (few && !selected) ? `<text x="${x}" y="${near(h, x, y) ? y + 24 : y - 14}" text-anchor="middle" class="sf-map-label is-strong">${escapeHtml(on ? h.name_ko : h.name_ko.split(/ [(（]/)[0])}</text>` : '');
    }).join('');
    const colors = [...new Set(Object.values(SF_FLOW_COLOR))];
    const legendOrigins = Object.entries(hot?.origins || {}).map(([k, l]) => `<span><i style="background:${SF_ORIGIN[k]}"></i>${escapeHtml(l)}</span>`).join('');
    return `<div class="cascade-map-wrap"><svg viewBox="${view.map(v => v.toFixed(1)).join(' ')}" class="cascade-map-svg sf-map" style="--sf-z:${(view[2] / GMAP.W).toFixed(2)}" role="img" aria-label="그림자 선대·밀수 해역 지도">
        <defs>${colors.map(c => `<marker id="sf-arrow-${c.slice(1)}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="${c}" /></marker>`).join('')}</defs>
        <rect width="${GMAP.W}" height="${GMAP.H}" fill="#0b1220" />
        ${geo ? gflowLand(geo, new Set(), null, lon0) : ''}
        ${shown.filter(h => h.id !== selected).map(h => flowsOf(h, false)).join('')}${sel ? flowsOf(sel, true) : ''}${marks}${endLabels}
      </svg></div>
      <div class="sf-hub-chips" role="group" aria-label="해역 고르기">${shown.map(h => `<button type="button" class="shipping-chip" data-sf-hot-pick="${escapeHtml(h.id)}" aria-pressed="${String(h.id === selected)}">${escapeHtml(h.name_ko.split(/ [(（]/)[0])}</button>`).join('')}</div>
      <details class="sf-more"><summary>지도 기호 설명</summary>
      <div class="mix-legend">${legendOrigins}<span>● 석유 환적</span><span>◆ 무기·군수품</span><span>■ 정제 세탁</span><span>바깥 고리 = 두 번째 나라</span></div>
      <div class="mix-legend"><span><i style="background:${SF_FLOW_COLOR.default}"></i>석유 흐름</span><span><i style="background:${SF_FLOW_COLOR.arms}"></i>무기</span><span><i style="background:${SF_FLOW_COLOR.laundering}"></i>정제 후 재수출</span><span>실선 보고됨 · 점선 추정 · 점점선 과거</span></div>
      <p class="shipping-note">${sel ? '' : '해역 표시를 누르면 그 해역의 카드와 출발 → 해역 → 도착 흐름, 그곳에 자주 머문 선박의 역추적 결과가 아래에 나옵니다. '}선은 실제 항로가 아니라 출발·도착을 잇는 개략선입니다.</p></details>`;
  };
  // 해역별 보고서·기사 수치 카드 + 같은 해역의 GFW 배회 집계. 나라·종류 필터.
  const sfHotspots = (hot, stsAct, auto = null, geo = null) => {
    const spots = asArray(hot?.hotspots);
    if (!spots.length) return '';
    const gfw = Object.fromEntries(asArray(stsAct?.hubs).filter(h => h.monthly && Object.keys(h.monthly).length).map(h => [h.id, h]));
    const [w0, w1] = asArray(stsAct?.window);
    const ms = [];
    if (w0 && w1) for (let d = new Date(`${w0}T00:00:00Z`); d <= new Date(`${w1}T00:00:00Z`); d.setUTCMonth(d.getUTCMonth() + 1)) ms.push(d.toISOString().slice(0, 7));
    const card = h => {
      const g = gfw[h.id];
      const ev = g ? Object.values(g.monthly).reduce((a, v) => a + (v.events || 0), 0) : 0;
      const lastV = g ? (g.monthly[ms[ms.length - 1]] || {}).vessels || 0 : 0;
      const sanc = g ? Object.values(g.monthly).reduce((a, v) => a + (v.sanctioned_events || 0), 0) : 0;
      return `<article class="sf-hot" data-id="${escapeHtml(h.id)}" data-origins="${escapeHtml(h.origins.join(' '))}" data-kinds="${escapeHtml(h.kinds.join(' '))}">
        <header><strong>${escapeHtml(h.name_ko)}</strong> <span class="impact-kind ${SF_STATUS_CLASS[h.status] || ''}">${escapeHtml(hot.status?.[h.status] || h.status)}</span></header>
        <div class="sf-hot-tags">${h.origins.map(o => `<span class="sf-tag" style="border-color:${SF_ORIGIN[o] || '#64748b'}"><i style="background:${SF_ORIGIN[o] || '#64748b'}"></i>${escapeHtml(hot.origins?.[o] || o)}</span>`).join('')}${h.kinds.map(k => `<span class="sf-tag">${escapeHtml(hot.kinds?.[k] || k)}</span>`).join('')}</div>
        <dl>
          <dt>무엇을</dt><dd>${escapeHtml(h.cargo_ko)}</dd>
          <dt>흐름</dt><dd>${escapeHtml(h.flow_ko)}</dd>
          <dt>보고된 규모</dt><dd><b>${escapeHtml(h.headline_ko)}</b> <small>(${escapeHtml(h.period)})</small></dd>
        </dl>
        <p>${escapeHtml(h.detail_ko)}</p>
        ${g ? `<div class="sf-hot-gfw">${sfSpark(Object.fromEntries(Object.entries(g.monthly).map(([m, v]) => [m, v.events || 0])), ms, SF_COLORS.a)}<span>GFW 환적형 배회 12개월 <b>${formatNumber(ev)}</b>건 · ${escapeHtml(ms[ms.length - 1] || '')} ${formatNumber(lastV)}척${stsAct.sanctions_match ? ` · 제재 선박 ${formatNumber(sanc)}건` : ''}${asArray(g.top_flags).length ? ` · 국적 ${asArray(g.top_flags).slice(0, 3).map(([f]) => escapeHtml(f)).join('·')}` : ''}</span></div>` : ''}
        ${(u => u ? `<div class="sf-hot-auto"><b>최근 보도</b> <small>(자동 수집 · 원문 확인 ${escapeHtml(u.checked_at || '')})</small><br>${escapeHtml(u.headline_ko)} <small>(${escapeHtml(u.period || '')})</small>${u.detail_ko ? `<br>${escapeHtml(u.detail_ko)}` : ''}<br><small>${asArray(u.sources).map(x => `<a href="${escapeHtml(x.url)}" target="_blank" rel="noopener">${escapeHtml(x.org || x.title || '원문')}</a> ${escapeHtml(x.date || '')}`).join(' · ')}</small></div>` : '')(auto?.updates?.[h.id])}
        ${h.caveat_ko ? `<p class="sf-hot-caveat">주의: ${escapeHtml(h.caveat_ko)}</p>` : ''}
        <p class="sf-hot-src">출처: ${h.sources.map(x => `<a href="${escapeHtml(x.url)}" target="_blank" rel="noopener">${escapeHtml(x.org)}</a> <small>${escapeHtml(x.date)}</small>`).join(' · ')}</p>
      </article>`;
    };
    sfHotCard = card;
    sfHotVessels = id => {
      const g = gfw[id];
      const vs = asArray(g?.top_vessels).filter(v => !v.lookup_error);
      if (!vs.length) return '';
      const row = v => `<tr>
          <td>${escapeHtml(asArray(v.names).slice(-1)[0] || v.name || '')}${asArray(v.names).length > 1 ? `<br><small style="color:#94a3b8">이전: ${escapeHtml(asArray(v.names).slice(0, -1).join(', '))}</small>` : ''}<br><small style="color:#64748b">MMSI ${escapeHtml(v.ssvid)}</small></td>
          <td>${escapeHtml(v.imo || '—')}</td>
          <td>${v.vessel_class === 'tanker' ? '<b>유조선</b>' : escapeHtml(SF_CLASS_KO[v.vessel_class] || v.vessel_class || '—')}</td>
          <td style="text-align:right">${v.gt ? formatNumber(v.gt) : '—'}</td>
          <td>${escapeHtml(asArray(v.flags).join(' → ') || v.flag || '—')}</td>
          <td style="text-align:right">${formatNumber(v.events)}</td>
          <td>${asArray(v.signals).filter(k => k !== 'no_registry').map(k => `<span class="impact-kind ${k === 'sanctioned' ? 'is-closure' : 'is-restriction'}">${escapeHtml(SF_SIGNAL_KO[k] || k)}</span>`).join(' ') || '—'}</td></tr>`;
      const head = ['선박', 'IMO', '선종', { label: '총톤수', align: 'right' }, '국적 (이력)', { label: '배회', align: 'right' }, '의심 정황'];
      const cov = g.coverage || {};
      const tankers = vs.filter(v => v.vessel_class === 'tanker');
      const tEv = tankers.reduce((a, v) => a + (v.events || 0), 0);
      const flagged = vs.filter(v => asArray(v.signals).some(k => k !== 'no_registry'));
      const SHOW = 12;
      return `<details class="sf-fold"><summary>이 해역에 자주 머문 선박 ${formatNumber(vs.length)}척 보기</summary>
        ${cov.events ? `<p class="shipping-note" style="margin-top:0">12개월 동안 이 해역에서 머문 선박 <b>${formatNumber(cov.vessels)}척</b> 중 자주 온 <b>${formatNumber(vs.length)}척</b>을 조회 — 전체 배회의 <b>${formatPct((cov.frequent_events || 0) / cov.events * 100, 0)}</b>. 그중 유조선 ${formatNumber(tankers.length)}척(전체 배회의 ${formatPct(tEv / cov.events * 100, 0)}), 의심 정황이 하나라도 있는 배 ${formatNumber(flagged.length)}척.${stsAct?.sanctions_match ? ` 제재 선박은 조회 여부와 상관없이 모든 배를 대조: ${formatNumber(cov.sanctioned_vessels || 0)}척, 배회 ${formatNumber(cov.sanctioned_events || 0)}건.` : ''}</p>` : ''}
        ${table(head, vs.slice(0, SHOW).map(row).join(''))}
        ${vs.length > SHOW ? `<details class="sf-more"><summary>나머지 ${vs.length - SHOW}척 더 보기</summary>${table(head, vs.slice(SHOW).map(row).join(''))}</details>` : ''}
        <p class="shipping-note">${escapeHtml(stsAct?.vessel_note_ko || '')}</p></details>`;
    };
    const chips = (key, items) => `<div class="impact-route-picks" data-sf-filter="${key}">${items.map(([v, label], i) => `<button type="button" class="shipping-chip" data-v="${escapeHtml(v)}" aria-pressed="${i ? 'false' : 'true'}">${escapeHtml(label)}</button>`).join('')}</div>`;
    const count = o => spots.filter(h => h.origins.includes(o)).length;
    return panel('', '어디서 옮겨 싣나', `
      <p class="sf-lead">해역을 누르면 무엇이 어디로 가는지 나옵니다.</p>
      <div data-sf-map>${sfHotMap(hot, geo, null)}</div>
      <div data-sf-pick></div>
      <details class="sf-fold"><summary>해역 카드 한꺼번에 보기</summary>
      ${chips('origin', [['', `전체 ${spots.length}`], ...Object.entries(hot.origins || {}).map(([k, l]) => [k, `${l} ${count(k)}`])])}
      ${chips('kind', [['', '모든 종류'], ...Object.entries(hot.kinds || {})])}
      <div class="sf-hot-grid">${spots.map(card).join('')}</div>
      <p class="shipping-empty" data-sf-hot-empty hidden>이 조합으로 보고된 해역이 없습니다.</p>
      <p class="shipping-note">${escapeHtml(hot.method_ko || '')} GFW 막대는 그 해역(상자)에서 항구 15km 밖·2~240시간 머문 비어선 건수로, 환적처럼 보이는 움직임을 센 대리 지표입니다(유조선 분류가 따로 없어 화물선 등이 섞임). 기간 ${escapeHtml(w0 || '')} ~ ${escapeHtml(w1 || '')}. 자료 정리 ${escapeHtml(hot.updated || '')}.
      <button type="button" class="shipping-link-button" data-sf-goto>글로벌 화물 흐름 (벌크) 지도 →</button></p></details>`);
  };
  const sfHotBind = (mount, hot, geo) => {
    const f = { origin: '', kind: '' };
    const pick = id => {
      const mapEl = mount.querySelector('[data-sf-map]');
      const out = mount.querySelector('[data-sf-pick]');
      const h = asArray(hot?.hotspots).find(x => x.id === id);
      if (!mapEl || !out) return;
      mapEl.innerHTML = sfHotMap(hot, geo, h ? id : null, mount.dataset.sfOrigin || '');
      out.innerHTML = h ? `<div class="sf-pick">${sfHotCard(h)}${sfHotVessels(id)}</div>` : '';
      bindMap();
    };
    const bindMap = () => mount.querySelectorAll('[data-sf-hot-pick]').forEach(el => {
      el.addEventListener('click', () => { mount.dataset.sfSelected = el.dataset.sfHotPick === mount.dataset.sfSelected ? '' : el.dataset.sfHotPick; pick(mount.dataset.sfSelected || null); });
      el.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); el.dispatchEvent(new MouseEvent('click')); } });
    });
    bindMap();
    mount.querySelectorAll('.sf-hot header strong').forEach(el => {
      el.style.cursor = 'pointer';
      el.title = '지도에서 보기';
      el.addEventListener('click', () => {
        const id = el.closest('.sf-hot')?.dataset.id;
        if (!id) return;
        mount.dataset.sfSelected = id; pick(id);
        mount.querySelector('[data-sf-map]')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    });
    const apply = () => {
      let shown = 0;
      mount.querySelectorAll('.sf-hot').forEach(el => {
        const ok = (!f.origin || el.dataset.origins.split(' ').includes(f.origin)) && (!f.kind || el.dataset.kinds.split(' ').includes(f.kind));
        el.hidden = !ok; shown += ok ? 1 : 0;
      });
      const empty = mount.querySelector('[data-sf-hot-empty]');
      if (empty) empty.hidden = shown > 0;
    };
    mount.querySelectorAll('[data-sf-filter]').forEach(group => group.addEventListener('click', e => {
      const btn = e.target.closest('button[data-v]');
      if (!btn) return;
      f[group.dataset.sfFilter] = btn.dataset.v;
      group.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
      apply();
    }));
    return pick;
  };
  // 월별 건수 미니 막대(12칸), 툴팁에 월·건수.
  const sfSpark = (monthly, months, color) => {
    const max = Math.max(1, ...months.map(m => monthly?.[m] || 0));
    return `<svg viewBox="0 0 ${months.length * 8} 24" class="sf-spark" role="img">${months.map((m, i) => { const v = monthly?.[m] || 0; const h = Math.max(v ? 2 : 0, v / max * 22); return `<rect x="${i * 8 + 1}" y="${(24 - h).toFixed(1)}" width="6" height="${h.toFixed(1)}" rx="1" fill="${color}"><title>${m}: ${v}건</title></rect>`; }).join('')}</svg>`;
  };

  // 작은 SVG 선그래프: 한 축, 2px 선, 8px 점, 점마다 툴팁, 끝에 직접 라벨.
  const sfLines = (months, series, { max = 100, unit = '%', h = 210 } = {}) => {
    const W = 640, H = h, L = 46, R = 130, T = 14, B = 26;
    const x = i => L + (months.length <= 1 ? 0 : i / (months.length - 1) * (W - L - R));
    const y = v => T + (1 - v / max) * (H - T - B);
    const ticks = [0, 0.25, 0.5, 0.75, 1].map(f => Math.round(max * f));
    const grid = ticks.map(v => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#1e293b" /><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end" font-size="10" fill="#94a3b8">${formatNumber(v)}${unit}</text>`).join('');
    const xl = months.map((m, i) => (i % Math.ceil(months.length / 8) === 0 || i === months.length - 1) ? `<text x="${x(i)}" y="${H - 8}" text-anchor="middle" font-size="10" fill="#94a3b8">${m.slice(2).replace('-', '.')}</text>` : '').join('');
    const dense = months.length > 18;   // 점이 많으면 마지막 점만 표시(선만으로 추세)
    const ends = [];
    const lines = series.map(s => {
      const pts = s.values.map((v, i) => finite(v) ? [x(i), y(v), v, months[i]] : null);
      const segs = []; let cur = [];
      pts.forEach(p => { if (p) cur.push(p); else if (cur.length) { segs.push(cur); cur = []; } });
      if (cur.length) segs.push(cur);
      const last = [...pts].reverse().find(Boolean);
      if (last) ends.push({ y: last[1], x: last[0], text: `${s.label} ${formatNumber(last[2], 0)}${unit}` });
      return segs.map(sg => `<path d="M${sg.map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join('L')}" fill="none" stroke="${s.color}" stroke-width="2" />`).join('')
        + pts.filter(Boolean).filter(p => !dense || p === last).map(p => `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="4" fill="${s.color}" stroke="#0b1220" stroke-width="2"><title>${escapeHtml(`${s.label} ${p[3]}: ${formatNumber(p[2], 1)}${unit}`)}</title></circle>`).join('')
        + (dense ? pts.filter(Boolean).map(p => `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="6" fill="transparent"><title>${escapeHtml(`${s.label} ${p[3]}: ${formatNumber(p[2], 1)}${unit}`)}</title></circle>`).join('') : '');
    }).join('');
    // 끝 라벨: 위에서부터 14px 이상 띄워 겹치지 않게
    ends.sort((a, b) => a.y - b.y);
    ends.forEach((e, k) => { e.ly = k ? Math.max(e.y, ends[k - 1].ly + 14) : e.y; });
    const labels = ends.map(e => `<text x="${(W - R + 10).toFixed(1)}" y="${(e.ly + 4).toFixed(1)}" font-size="11" fill="#e2e8f0">${escapeHtml(e.text)}</text>`).join('');
    return `<svg viewBox="0 0 ${W} ${H}" class="sf-chart" role="img">${grid}${xl}${lines}${labels}</svg>`;
  };

  // 누적 막대(월별): 2px 표면 간격, 막대마다 툴팁.
  const sfStack = (rows, cats, { h = 220, fmt = v => formatMt(v), pick = false, label = '' } = {}) => {
    const W = 640, H = h, L = 48, R = 8, T = 10, B = 26;
    const max = Math.max(1, ...rows.map(r => cats.reduce((a, [k]) => a + (r.v[k] || 0), 0)));
    const bw = Math.max(6, (W - L - R) / rows.length - 6);
    const y = v => (H - B) - v / max * (H - T - B);
    const ticks = [0, max / 2, max].map(v => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#1e293b" /><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end" font-size="10" fill="#94a3b8">${escapeHtml(fmt(v))}</text>`).join('');
    const bars = rows.map((r, i) => {
      const x0 = L + i * ((W - L - R) / rows.length) + 3;
      let acc = 0;
      // 얇은 칸은 손가락으로 누르기 어려우니, 달 세로줄 전체도 눌리게 한다(그 달 전체가 열린다).
      const column = pick ? `<rect class="sf-stack-month" data-sf-pick-month="${escapeHtml(r.label)}" x="${(x0 - 3).toFixed(1)}" y="${T}" width="${((W - L - R) / rows.length).toFixed(1)}" height="${H - T}" fill="transparent" />` : '';
      return column + cats.map(([k, label, color]) => {
        const v = r.v[k] || 0;
        if (!(v > 0)) return '';
        const y1 = y(acc + v), y0 = y(acc);
        acc += v;
        return `<rect x="${x0.toFixed(1)}" y="${(y1 + 1).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(0, y0 - y1 - 2).toFixed(1)}" rx="2" fill="${color}"${pick ? ` class="sf-stack-seg" data-sf-pick-month="${escapeHtml(r.label)}" data-sf-pick-cat="${escapeHtml(k)}" role="button" tabindex="-1" aria-pressed="false" aria-label="${escapeHtml(`${r.label} ${label} ${fmt(v)}, 상세 보기`)}"` : ''}><title>${escapeHtml(`${r.label} ${label}: ${fmt(v)}`)}</title></rect>`;
      }).join('') + ((i % Math.ceil(rows.length / 8) === 0 || i === rows.length - 1) ? `<text x="${(x0 + bw / 2).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="10" fill="#94a3b8">${escapeHtml(r.label.slice(2).replace('-', '.'))}</text>` : '');
    }).join('');
    return `<svg viewBox="0 0 ${W} ${H}" class="sf-chart" role="${pick ? 'group' : 'img'}"${label ? ` aria-label="${escapeHtml(label)}"` : ''}>${ticks}${bars}</svg>`;
  };

  // ---- CREA: 달 × 도착국. 막대를 누르면 그 달 도착국 전체가 펼쳐진다.
  const sfRegionNames = typeof Intl !== 'undefined' && Intl.DisplayNames ? new Intl.DisplayNames(['ko'], { type: 'region' }) : null;
  const sfCountryName = iso => {
    const known = SF_DEST.find(([k]) => k === iso);
    if (known) return known[1];
    if (!/^[A-Z]{2}$/.test(iso)) return iso === '?' ? '도착지 미상' : iso;
    try { return sfRegionNames?.of(iso) || iso; } catch { return iso; }
  };
  // 화물마다 상위 3개국을 따로 칠하고 나머지는 기타로 묶는다. 인도·중국·튀르키예의 색은 화물이 바뀌어도 그대로다.
  const sfCreaCats = (months, cargo) => {
    if (cargo === 'crude_oil') return [...SF_DEST, ['other', '기타·미상', SF_COLORS.other]];
    const sum = {};
    months.forEach(m => Object.entries(m.tonnes?.[cargo] || {}).forEach(([iso, t]) => { sum[iso] = (sum[iso] || 0) + t; }));
    const top = Object.keys(sum).filter(iso => /^[A-Z]{2}$/.test(iso)).sort((a, b) => sum[b] - sum[a]).slice(0, 3);
    let extra = 0;
    return [...top.map(iso => [iso, sfCountryName(iso), SF_DEST.find(([k]) => k === iso)?.[2] || SF_DEST_EXTRA[extra++] || SF_COLORS.a]), ['other', '기타·미상', SF_COLORS.other]];
  };
  const sfPrevMonth = month => { const d = new Date(`${month}-01T00:00:00Z`); d.setUTCMonth(d.getUTCMonth() - 1); return d.toISOString().slice(0, 7); };
  // 한 달의 상세: 도착국별 톤·비중·전월 대비. 전월 자료가 없으면 prev 는 null.
  const sfCreaDetail = (months, cargo, month, cat = 'all') => {
    const now = months.find(m => m.month === month)?.tonnes?.[cargo] || {};
    const before = months.find(m => m.month === sfPrevMonth(month));
    const prev = before ? before.tonnes?.[cargo] || {} : null;
    const named = sfCreaCats(months, cargo).map(([k]) => k).filter(k => k !== 'other');
    const inCat = iso => cat === 'all' || (cat === 'other' ? !named.includes(iso) : iso === cat);
    const sumOf = (o, f = () => true) => Object.entries(o).reduce((a, [iso, t]) => a + (f(iso) ? t : 0), 0);
    const total = sumOf(now);
    const rows = Object.entries(now).sort((a, b) => b[1] - a[1]).map(([iso, t]) => ({ iso, t, share: total ? t / total * 100 : 0, prev: prev ? prev[iso] || 0 : null, picked: inCat(iso) }));
    return {
      month, cargo, cat, total, prevTotal: prev ? sumOf(prev) : null, rows,
      picked: { t: sumOf(now, inCat), prev: prev ? sumOf(prev, inCat) : null },
      gone: prev ? Object.entries(prev).filter(([iso, t]) => t > 0 && !now[iso] && inCat(iso)).sort((a, b) => b[1] - a[1]) : []
    };
  };
  const sfChange = (t, prev) => {
    if (prev === null) return '전월 자료 없음';
    if (!prev) return t ? '전월 0' : '—';
    const d = t - prev;
    return `${d >= 0 ? '+' : '−'}${formatPct(Math.abs(d) / prev * 100, 0)} <small>(${d >= 0 ? '+' : '−'}${formatNumber(Math.abs(d))}t)</small>`;
  };
  const sfCreaDetailHtml = (months, cargo, month, cat) => {
    const d = sfCreaDetail(months, cargo, month, cat);
    const cats = sfCreaCats(months, cargo);
    const list = months.filter(m => m.tonnes?.[cargo]).map(m => m.month);
    const at = list.indexOf(month);
    const step = (to, text, name) => `<button type="button" class="shipping-chip" data-sf-detail-month="${escapeHtml(to || '')}" aria-label="${name}"${to ? '' : ' disabled'}>${text}</button>`;
    const label = cat === 'all' ? '전체' : cats.find(([k]) => k === cat)?.[1] || cat;
    const head = ['도착국', { label: '톤', align: 'right' }, { label: '비중', align: 'right' }, { label: '전월 대비', align: 'right' }];
    const row = (r, mark) => `<tr${mark ? ' class="sf-row-picked"' : ''}><td>${escapeHtml(sfCountryName(r.iso))}</td><td style="text-align:right">${formatNumber(r.t)}</td><td style="text-align:right">${formatPct(r.share, 1)}</td><td style="text-align:right">${sfChange(r.t, r.prev)}</td></tr>`;
    const sumRow = (name, t, prev) => `<tr class="sf-row-total"><td>${escapeHtml(name)}</td><td style="text-align:right">${formatNumber(t)}</td><td style="text-align:right">${formatPct(d.total ? t / d.total * 100 : 0, 1)}</td><td style="text-align:right">${sfChange(t, prev)}</td></tr>`;
    const others = d.rows.filter(r => r.picked);
    return `<div class="sf-detail">
      <div class="sf-detail-head">
        <h3 class="expo-h">${escapeHtml(month)} · ${escapeHtml(SF_CARGO.find(([k]) => k === cargo)?.[1] || cargo)} · ${escapeHtml(label)}</h3>
        <div class="sf-detail-nav">${step(list[at - 1], '← 전달', '이전 달')}${step(list[at + 1], '다음 달 →', '다음 달')}<button type="button" class="shipping-chip" data-sf-detail-close>닫기</button></div>
      </div>
      <div class="impact-route-picks" role="group" aria-label="도착국 묶음">${[['all', '전체'], ...cats].map(([k, l]) => `<button type="button" class="shipping-chip" data-sf-detail-cat="${escapeHtml(k)}" aria-pressed="${String(k === cat)}">${escapeHtml(l)}</button>`).join('')}</div>
      <p class="sf-detail-sum"><b>${escapeHtml(label)} ${formatNumber(d.picked.t)}t</b> · 전체의 ${formatPct(d.total ? d.picked.t / d.total * 100 : 0, 1)} · 전월 대비 ${sfChange(d.picked.t, d.picked.prev)}</p>
      ${cat === 'other' ? `<h4 class="sf-detail-sub">기타·미상에 든 나라 ${others.length}곳</h4>${others.length ? table(head, others.map(r => row(r)).join('') + sumRow('기타·미상 합계', d.picked.t, d.picked.prev)) : '<p class="shipping-empty">이 달에는 없습니다.</p>'}${others.some(r => r.iso === '?') ? '' : '<p class="shipping-note">이 달 자료에는 도착지를 모르는 물량이 따로 적혀 있지 않습니다.</p>'}` : ''}
      ${d.gone.length ? `<p class="shipping-note">전월에는 있었고 이 달에는 없는 나라: ${d.gone.map(([iso, t]) => `${escapeHtml(sfCountryName(iso))} ${formatNumber(t)}t`).join(' · ')}</p>` : ''}
      ${(body => cat === 'other' ? `<details class="sf-more"><summary>도착국 전체 ${d.rows.length}곳 보기</summary>${body}</details>` : `<h4 class="sf-detail-sub">도착국 전체 ${d.rows.length}곳</h4>${body}`)(table(head, d.rows.map(r => row(r, cat !== 'all' && r.picked)).join('') + sumRow('합계', d.total, d.prevTotal)))}
    </div>`;
  };
  const sfCreaPanel = (sf, cargo) => {
    const months = asArray(sf.crea?.months).filter(m => m.tonnes?.[cargo]);
    const cats = sfCreaCats(months, cargo);
    const keys = cats.map(([k]) => k);
    const rows = months.map(m => {
      const v = {};
      Object.entries(m.tonnes[cargo]).forEach(([iso, t]) => { const k = keys.includes(iso) ? iso : 'other'; v[k] = (v[k] || 0) + t; });
      return { label: m.month, v };
    });
    const last = rows[rows.length - 1];
    const total = last ? Object.values(last.v).reduce((a, b) => a + b, 0) : 0;
    const available = SF_CARGO.filter(([k]) => asArray(sf.crea?.months).some(m => m.tonnes?.[k]));
    return `
      <div class="impact-route-picks" role="group" aria-label="화물 종류">${available.map(([k, l]) => `<button type="button" class="shipping-chip" data-sf-cargo="${k}" aria-pressed="${String(k === cargo)}">${escapeHtml(l)}</button>`).join('')}</div>
      ${rows.length ? `<p class="shipping-note" style="margin-top:6px">막대를 누르면 그 달에 산 나라가 모두 나옵니다.</p>${sfStack(rows, cats, { pick: true, label: '달별 도착국 누적 막대. 화살표 키로 옮기고 Enter로 상세를 엽니다.' })}` : '<p class="shipping-empty">CREA 자료가 아직 없습니다.</p>'}
      <div class="mix-legend">${cats.map(([, label, color]) => `<span><i style="background:${color}"></i>${escapeHtml(label)}</span>`).join('')}</div>
      <div data-sf-crea-detail aria-live="polite"></div>
      ${last ? `<p class="shipping-note">${escapeHtml(last.label)}: ${cats.slice(0, 3).filter(([k]) => last.v[k]).map(([k, label]) => `${escapeHtml(label)} ${formatMt(last.v[k])} (${formatPct(last.v[k] / total * 100, 0)})`).join(' · ')} · 합계 ${formatMt(total)}. 그림자 선대만이 아니라 러시아 수출 전체입니다. 출처 CREA.</p>` : ''}`;
  };
  const sfCreaBind = (slot, sf) => {
    const months = asArray(sf.crea?.months);
    const open = (month, cat, focus = '') => {
      const box = slot.querySelector('[data-sf-crea-detail]');
      if (!box) return;
      slot.querySelectorAll('.sf-stack-seg').forEach(el => {
        const on = el.dataset.sfPickMonth === month && (cat === 'all' || el.dataset.sfPickCat === cat);
        el.classList.toggle('is-picked', on);
        el.setAttribute('aria-pressed', String(on));
      });
      box.innerHTML = month ? sfCreaDetailHtml(months, sfCargo, month, cat) : '';
      box.querySelectorAll('[data-sf-detail-cat]').forEach(b => b.addEventListener('click', () => open(month, b.dataset.sfDetailCat, `[data-sf-detail-cat="${b.dataset.sfDetailCat}"]`)));
      box.querySelectorAll('[data-sf-detail-month]').forEach(b => b.addEventListener('click', () => open(b.dataset.sfDetailMonth, cat, `[aria-label="${b.getAttribute('aria-label')}"]`)));
      box.querySelector('[data-sf-detail-close]')?.addEventListener('click', () => { open('', ''); slot.querySelector('.sf-stack-seg[tabindex="0"]')?.focus({ preventScroll: true }); });
      if (focus) { const el = box.querySelector(focus); (el?.disabled ? box.querySelector('[data-sf-detail-close]') : el)?.focus({ preventScroll: true }); }
      else if (month) box.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' });
    };
    const draw = () => {
      slot.innerHTML = sfCreaPanel(sf, sfCargo);
      slot.querySelectorAll('[data-sf-cargo]').forEach(b => b.addEventListener('click', () => { sfCargo = b.dataset.sfCargo; draw(); slot.querySelector(`[data-sf-cargo="${sfCargo}"]`)?.focus({ preventScroll: true }); }));
      const segs = [...slot.querySelectorAll('.sf-stack-seg')];
      // 탭 정지점은 하나, 칸 사이는 화살표로 옮긴다.
      const stop = el => { segs.forEach(x => x.setAttribute('tabindex', x === el ? '0' : '-1')); };
      if (segs.length) stop(segs.find(x => x.dataset.sfPickMonth === segs[segs.length - 1].dataset.sfPickMonth));
      slot.querySelectorAll('.sf-stack-month').forEach(el => el.addEventListener('click', () => open(el.dataset.sfPickMonth, 'all')));
      segs.forEach(el => {
        el.addEventListener('click', () => { stop(el); open(el.dataset.sfPickMonth, el.dataset.sfPickCat); });
        el.addEventListener('keydown', e => {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(el.dataset.sfPickMonth, el.dataset.sfPickCat); return; }
          const move = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
          if (!move) return;
          e.preventDefault();
          const ms = [...new Set(segs.map(x => x.dataset.sfPickMonth))];
          const same = m => segs.filter(x => x.dataset.sfPickMonth === m);
          let next;
          if (move[1]) { const col = same(el.dataset.sfPickMonth); next = col[col.indexOf(el) + move[1]]; }
          else { const col = same(ms[ms.indexOf(el.dataset.sfPickMonth) + move[0]]); next = col.find(x => x.dataset.sfPickCat === el.dataset.sfPickCat) || col[0]; }
          if (next) { stop(next); next.focus(); }
        });
      });
    };
    draw();
  };

  // ---- 나라별 보기: 제재 선박, 환적 해역, 수출량과 도착국. 그림자 비중은 KSE가 있는 러시아에만 쓴다.
  const sfMan = kbd => `하루 ${formatNumber(kbd / 10, kbd % 10 ? 1 : 0)}만 배럴`;
  const sfSrc = list => asArray(list).map(x => `<a href="${escapeHtml(x.url)}" target="_blank" rel="noopener">${escapeHtml(x.org)}</a> <small>${escapeHtml(x.date || '')}</small>`).join(' · ');
  const sfAdded12 = (sx, key) => {
    const cum = asArray(sx?.cumulative);
    const last = cum[cum.length - 1];
    if (!last) return null;
    const cut = `${Number(last.month.slice(0, 4)) - 1}${last.month.slice(4)}`;
    const base = [...cum].reverse().find(r => r.month <= cut);
    return base ? { n: (last[key] || 0) - (base[key] || 0), from: cut, to: last.month } : null;
  };
  const sfSanctionTrend = (sx, key, label, color) => {
    const cum = asArray(sx?.cumulative);
    if (!cum.length) return '';
    const top = Math.max(...cum.map(r => r[key] || 0), 4);
    const unit = top > 200 ? 100 : 20;
    return panel('OPENSANCTIONS', `${label} 관련 제재 선박 추이 (누적)`, `
      ${sfLines(cum.map(r => r.month), [{ label, color, values: cum.map(r => r[key] ?? 0) }], { max: Math.ceil(top / unit) * unit, unit: '척', h: 180 })}
      <p class="shipping-note">${escapeHtml(cum[0].month)} ~ ${escapeHtml(cum[cum.length - 1].month)}. 지금 제재 명단에 있는 배를 지정된 달에 따라 쌓은 수라, 그사이 명단에서 빠진 배는 들어 있지 않습니다. 여러 나라 제재에 걸린 배는 한 번만 세는데 러시아, 이란, 베네수엘라, 북한 순으로 먼저 맞는 쪽에 넣습니다.${key === 'russia' ? '' : ` 그래서 실제로 ${escapeHtml(label)} 제재에 걸린 배는 이보다 많을 수 있습니다.`} 출처: <a href="${escapeHtml(sx.url || '#')}" target="_blank" rel="noopener">OpenSanctions</a>.</p>`);
  };
  const sfReportTable = items => table(['기간', '수치', '무엇을 셌나', '상대국', '집계·출처'], asArray(items).map(x => `<tr>
      <td>${escapeHtml(x.period)}</td><td><b>${escapeHtml(x.value_ko)}</b></td>
      <td>${escapeHtml(x.measure_ko)}${x.caveat_ko ? `<br><small class="sf-hot-caveat">${escapeHtml(x.caveat_ko)}</small>` : ''}</td>
      <td>${escapeHtml(x.dest_ko)}</td><td>${escapeHtml(x.by)}<br><small>${sfSrc(x.sources)}</small></td></tr>`).join(''));
  const sfComtrade = (flows, iso, label) => {
    const ct = flows?.comtrade;
    const years = ct?.countries?.[iso];
    if (!years) return '';
    const ys = Object.keys(years).sort();
    const names = [...new Set(ys.flatMap(y => years[y].buyers.map(b => b.name_ko)))];
    const at = (y, n) => years[y].buyers.find(b => b.name_ko === n)?.tonnes;
    const sums = ys.map(y => years[y].buyers.reduce((a, b) => a + b.tonnes, 0));
    const noChina = ys.filter(y => years[y].china_filed && !at(y, '중국'));
    return panel('UN COMTRADE', `수입국이 신고한 ${label}산 원유 (연간, 톤)`, `
      <div class="sf-narrow">${names.length ? table(['수입국', ...ys.map(y => ({ label: `${y}년`, align: 'right' }))], names.map(n => `<tr><td>${escapeHtml(n)}</td>${ys.map(y => `<td style="text-align:right">${finite(at(y, n)) ? formatMt(at(y, n)) : '신고 없음'}</td>`).join('')}</tr>`).join('')
        + `<tr class="sf-row-total"><td>합계</td>${sums.map(t => `<td style="text-align:right">${t ? formatMt(t) : '—'}</td>`).join('')}</tr>`) : '<p class="shipping-empty">신고한 나라가 없습니다.</p>'}</div>
      ${iso === 'IRN' && noChina.length ? `<p class="shipping-callout">중국은 ${noChina.join('·')}년 원유 수입을 신고했지만 이란산은 적지 않았습니다. 그래서 이 통계로는 이란 수출 규모를 알 수 없습니다.</p>` : ''}
      <p class="shipping-note">세관에 신고된 수입(HS 2709)만 들어 있어, 원산지를 바꿔 신고한 물량은 빠집니다. 우리가 조회하는 주요 수입국 가운데 ${ys.map(y => `${y}년 ${formatNumber(years[y].reporters_filed)}개국`).join(', ')}이 신고했습니다. 1천 톤 미만은 뺐습니다. 출처: <a href="${escapeHtml(ct.url)}" target="_blank" rel="noopener">UN Comtrade</a>, 수집 ${escapeHtml(formatDate(ct.fetched_at))}</p>`);
  };
  const sfEia = flows => {
    const months = asArray(flows?.eia?.months).slice(-24);
    if (!months.length) return '';
    const last = months[months.length - 1];
    return panel('미국 EIA', '미국에 도착한 베네수엘라 원유 (공식 월별 통계)', `
      ${sfLines(months.map(m => m.month), [{ label: '미국행', color: SF_COLORS.c, values: months.map(m => m.kbd / 10) }], { max: Math.ceil(Math.max(...months.map(m => m.kbd), 10) / 200) * 20, unit: '만', h: 180 })}
      <p class="shipping-note">세로축은 하루 만 배럴. ${escapeHtml(last.month)} ${sfMan(last.kbd)}. 미국 세관을 통과한 합법 수입이라 그림자 선대 물량이 아닙니다. 출처: <a href="${escapeHtml(flows.eia.url)}" target="_blank" rel="noopener">EIA</a>, 수집 ${escapeHtml(formatDate(flows.eia.fetched_at))}${flows.eia.status === 'error' ? ' (최근 수집 실패, 이전 값)' : ''}</p>`);
  };
  const sfVenMonthly = monthly => {
    const rows = asArray(monthly?.rows);
    if (!rows.length) return '';
    const DEST = [['US', '미국'], ['IN', '인도'], ['EU', '유럽'], ['CN', '중국']];
    const max = Math.max(...rows.map(r => r.total_kbd));
    const cell = v => `<td style="text-align:right">${finite(v) ? formatNumber(v / 10, 1) : '—'}</td>`;
    return panel('보도 수치', '보도된 베네수엘라 석유 수출과 도착국 (하루 만 배럴)', `
      <p class="shipping-callout">${escapeHtml(monthly.note_ko)}</p>
      ${table(['달', '전체 수출', ...DEST.map(([, l]) => ({ label: l, align: 'right' })), '출처'], [...rows].reverse().map(r => `<tr><td>${escapeHtml(r.month)}</td>
        <td><div class="sf-cellbar"><i style="width:${(r.total_kbd / max * 100).toFixed(1)}%"></i><span>${formatNumber(r.total_kbd / 10, 1)}</span></div></td>
        ${DEST.map(([k]) => cell(r.dest_kbd[k])).join('')}<td><small>${sfSrc(r.sources)}</small></td></tr>`).join(''))}
      <p class="shipping-note">${escapeHtml(monthly.name_ko)}. — 는 그 기사에서 확인하지 못한 값이며 0이라는 뜻이 아닙니다.</p>`);
  };
  // 첫 화면은 한 줄 결론 → 그림 하나 → 사실 몇 개. 표와 출처는 접어 둔다.
  const sfHero = (title, lead, visual) => `<section class="shipping-panel sf-hero"><h2>${escapeHtml(title)}</h2>${lead ? `<p class="sf-lead">${lead}</p>` : ''}${visual}</section>`;
  const sfSplitBar = (parts, fmt) => {
    const total = parts.reduce((a, [, v]) => a + v, 0) || 1;
    return `<div class="sf-split" role="img" aria-label="${escapeHtml(parts.map(([l, v]) => `${l} ${fmt(v)}`).join(', '))}">${parts.map(([, v, c]) => `<i style="flex:${(v / total).toFixed(4)};background:${c}"></i>`).join('')}</div>
      <ul class="sf-split-key">${parts.map(([l, v, c]) => `<li><i style="background:${c}"></i><span>${escapeHtml(l)}</span><b>${escapeHtml(fmt(v))}</b></li>`).join('')}</ul>`;
  };
  const sfFacts = (sx, key, label, hubs) => {
    const add = sfAdded12(sx, key);
    return `<ul class="sf-facts"><li><b>${formatNumber(sx?.by_program?.[key] || 0)}척</b><span>${escapeHtml(label)} 관련 제재 선박${add ? `<br>최근 1년 새 ${add.n ? `+${formatNumber(add.n)}척` : '추가 없음'}` : ''}</span></li>${hubs ? `<li><b>${hubs}곳</b><span>${escapeHtml(label)} 관련 해역<br>아래 지도에서 확인</span></li>` : ''}</ul>`;
  };
  const sfFold = (title, body) => `<details class="sf-fold"><summary>${escapeHtml(title)}</summary><div class="sf-fold-body">${body}</div></details>`;
  // 같은 기관이 같은 방식으로 센 두 시점만 한 쌍으로 비교한다. 막대 길이는 쌍 안에서만 뜻이 있다.
  const sfPairs = pairs => `<div class="sf-pairs">${asArray(pairs).map(x => {
    const max = Math.max(x.before.kbd, x.after.kbd, 1);
    const bar = (d, now) => `<div class="sf-pair-row${now ? ' is-now' : ''}"><span>${escapeHtml(d.label)}</span><div><i style="width:${(d.kbd / max * 100).toFixed(1)}%"></i></div><b>${escapeHtml(d.text)}</b></div>`;
    return `<article><h3>${escapeHtml(x.title)}</h3>${bar(x.before)}${bar(x.after, true)}<p>${escapeHtml(x.by)} · ${sfSrc(x.sources)}</p></article>`;
  }).join('')}</div>`;
  const SF_VEN_DEST = [['US', '미국', SF_COLORS.d], ['IN', '인도', SF_COLORS.a], ['EU', '유럽', SF_COLORS.c], ['CN', '중국', SF_COLORS.b]];
  const sfVenCharts = monthly => {
    const rows = asArray(monthly?.rows);
    const m = rows[rows.length - 1];
    if (!m) return '';
    const split = r => { const v = {}; let rest = r.total_kbd; SF_VEN_DEST.forEach(([k]) => { if (finite(r.dest_kbd[k])) { v[k] = r.dest_kbd[k]; rest -= r.dest_kbd[k]; } }); v.other = Math.max(0, rest); return v; };
    const man = v => `${formatNumber(v / 10, v % 10 ? 1 : 0)}만`;
    const cats = [...SF_VEN_DEST, ['other', '나머지·기사에 없음', SF_COLORS.other]];
    const now = split(m);
    const top = SF_VEN_DEST.filter(([k]) => now[k]).sort((x, y) => now[y[0]] - now[x[0]])[0];
    return sfHero(top ? `베네수엘라 석유는 ${top[1]}으로 가장 많이 갑니다`.replace(/(인도|유럽|중국|미국)으로/, (_, n) => `${n}${n === '인도' ? '로' : '으로'}`) : '베네수엘라 석유 수출',
      `${escapeHtml(m.month)} 하루 <b>${man(m.total_kbd)} 배럴</b>. 대부분 미국 허가를 받은 거래라 그림자 선대가 나른 양으로 보면 안 됩니다.`,
      sfSplitBar(cats.filter(([k]) => now[k] > 0).map(([k, l, c]) => [l, now[k], c]), man))
      + panel('', '달마다 얼마나, 어디로 갔나', `${sfStack(rows.map(r => ({ label: r.month, v: split(r) })), cats, { fmt: v => man(v), label: '베네수엘라 석유 수출 달별 누적 막대, 하루 만 배럴' })}
        <div class="mix-legend">${cats.map(([, l, c]) => `<span><i style="background:${c}"></i>${escapeHtml(l)}</span>`).join('')}</div>
        <p class="shipping-note">하루 배럴. 로이터 보도를 옮긴 값이며 공식 월별 통계가 아닙니다.</p>`);
  };
  const sfRussia = (sf, facts, detail) => {
    const kse = asArray(sf.kse?.months);
    const latest = [...kse].reverse().find(m => finite(m.shadow_share_total)) || kse[kse.length - 1] || {};
    const latestT = [...kse].reverse().find(m => finite(m.shadow_tankers_pct) || finite(m.crude_tankers_shadow_pct)) || {};
    const pctTxt = v => finite(v) ? formatPct(v, v % 1 ? 1 : 0) : '—';
    const months = kse.map(m => m.month);
    // KSE 추세: 전체(원유+제품) 비중과, 옛 형식 달의 원유 비중
    const kseChart = sfLines(months, [
      { label: '전체', color: SF_COLORS.a, values: kse.map(m => m.shadow_share_total) },
      { label: '원유', color: SF_COLORS.b, values: kse.map(m => m.crude_share) },
      { label: '유조선', color: SF_COLORS.c, values: kse.map(m => m.shadow_tankers_pct ?? m.crude_tankers_shadow_pct) }
    ]);
    const share = latest.shadow_share_total;
    const mb = v => `하루 ${formatNumber(v * 100)}만 배럴`;
    const visual = latest.shadow_exports_mbd && latest.exports_total_mbd
      ? sfSplitBar([['그림자 선대', latest.shadow_exports_mbd, SF_COLORS.a], ['그 밖의 유조선', latest.exports_total_mbd - latest.shadow_exports_mbd, SF_COLORS.other]], mb) : '';
    return sfHero(finite(share) ? `러시아 석유 10배럴 중 약 ${Math.round(share / 10)}배럴을 그림자 선대가 나릅니다` : '러시아 석유와 그림자 선대',
      `${escapeHtml(latest.month || '')} 해상 수출의 <b>${pctTxt(share)}</b>.${finite(latest.eu_designated_share_of_shadow) ? ` 그중 ${pctTxt(latest.eu_designated_share_of_shadow)}는 이미 EU 제재 명단에 오른 배가 실었습니다.` : ''} <small>KSE Institute</small>`, visual + facts)
      + panel('', '러시아 연료는 어느 나라가 사나', '<div data-sf-crea></div>')
      + sfFold('그림자 비중 추이와 제재 선박 추이', `${panel('KSE INSTITUTE', '러시아 석유 수출에서 그림자 선대 비중 (월별)', `
        ${kseChart}
        <div class="mix-legend"><span><i style="background:${SF_COLORS.a}"></i>전체(원유+제품) 물량 중 그림자 선대</span><span><i style="background:${SF_COLORS.b}"></i>원유만 (2026년 5월까지 보고)</span><span><i style="background:${SF_COLORS.c}"></i>수출에 쓰인 유조선 중 그림자 선대</span></div>
        ${latest.evidence ? `<p class="shipping-note">최신 보고서 원문: “${escapeHtml(Object.values(latest.evidence)[0] || '')}” <a href="${escapeHtml(latest.url || '#')}" target="_blank" rel="noopener">PDF ↗</a></p>` : ''}
        <p class="shipping-note">${escapeHtml(sf.kse?.definition_ko || '')} KSE가 2026년 7월호부터 원유·제품을 합친 수치로 바꿔, 그 전 달은 원유·제품 비중과 물량으로 전체 비중을 다시 계산했습니다(원유 물량이 없는 달은 비움).</p>`)}${detail}`);
  };
  const sfCountryView = (key, { sf, hot, flows, reports }) => {
    const [, label, iso] = SF_COUNTRIES.find(([k]) => k === key);
    const sx = sf.sanctions || {};
    const trend = sfSanctionTrend(sx, key, label, SF_PROGRAM.find(([k]) => k === key)[2]);
    const facts = sfFacts(sx, key, label, asArray(hot?.hotspots).filter(h => asArray(h.origins).includes(iso)).length);
    if (key === 'russia') return sfRussia(sf, facts, trend);
    const rep = reports?.origins?.[iso] || {};
    const items = key === 'venezuela' && asArray(flows?.eia?.months).length ? [] : asArray(rep.items);
    const story = key === 'venezuela' ? sfVenCharts(rep.monthly).replace('</section>', `${facts}</section>`)
      : rep.headline_ko ? sfHero(rep.headline_ko, escapeHtml(rep.lead_ko || ''), sfPairs(rep.pairs) + facts) : '';
    return `${story || sfHero(`${label} 석유와 그림자 선대`, '보도 수치를 불러오지 못했습니다.', facts)}
      ${sfFold('자세한 수치와 출처', `
      <p class="shipping-callout">${escapeHtml(label)}의 그림자 선대 비중을 달마다 내는 공개 자료는 찾지 못했습니다. 그래서 비중은 추정하지 않았고, 러시아 수치와 나란히 비교하지 않습니다.</p>
      ${sfVenMonthly(rep.monthly)}${key === 'venezuela' ? sfEia(flows) : ''}
      ${items.length ? panel('보도 수치', key === 'venezuela' ? '미국 EIA 발표 (월별 통계 수집 전)' : key === 'iran' ? '보도된 이란 석유 수출과 도착국' : `보도된 ${label} 밀수 규모`, `${rep.note_ko ? `<p class="shipping-callout">${escapeHtml(rep.note_ko)}</p>` : ''}${sfReportTable(items)}`) : ''}
      ${sfComtrade(flows, iso, label)}${trend}
      ${reports ? `<p class="shipping-note">${escapeHtml(reports.method_ko)} 정리 ${escapeHtml(reports.updated)}.</p>` : ''}`)}`;
  };

  const renderShadowFleet = (data, root) => {
    root.innerHTML = pageShell('shipping_shadow', '<div data-sf><p class="shipping-empty">그림자 선대 자료를 불러오는 중…</p></div>', data);
    const mount = root.querySelector('[data-sf]');
    const soft = load => load().catch(() => null);
    Promise.all([loadShadow(), soft(loadSts), soft(loadHot), soft(loadHotAuto), soft(loadWorldGeo), soft(loadOriginFlows), soft(loadOriginReports)]).then(([sf, stsAct, hot, hotAuto, geo, flows, reports]) => {
      if (!mount.isConnected) return;
      // OpenSanctions: 프로그램별, 제재 주체별, 누적
      const sx = sf.sanctions || {};
      const prog = sx.by_program || {};
      const maxProg = Math.max(1, ...Object.values(prog));
      const auths = Object.entries(sx.by_authority || {}).sort((a, b) => Object.values(b[1]).reduce((x, y) => x + y, 0) - Object.values(a[1]).reduce((x, y) => x + y, 0));
      const cum = asArray(sx.cumulative);
      const cumChart = cum.length ? sfLines(cum.map(r => r.month), SF_PROGRAM.slice(0, 4).map(([k, label, color]) => ({ label, color, values: cum.map(r => r[k] ?? 0) })),
        { max: Math.ceil(Math.max(...cum.map(r => r.russia || 0), 10) / 100) * 100, unit: '척' }) : '';
      mount.innerHTML = `
        <div class="sf-countries" role="group" aria-label="나라 고르기">${SF_COUNTRIES.map(([k, label]) => `<button type="button" data-sf-country-pick="${k}"><strong>${escapeHtml(label)}</strong><small>제재 ${formatNumber(prog[k] || 0)}척</small></button>`).join('')}</div>
        <div data-sf-country></div>
        <div data-sf-hot></div>
        ${sfFold('제재 선박: 나라끼리 비교', panel('OPENSANCTIONS', '제재 대상 선박 전체 — 프로그램·제재 주체별', `
          <div class="sf-bars">${SF_PROGRAM.filter(([k]) => prog[k]).map(([k, label, color]) => `<div class="impact-bar-row"><span class="impact-bar-name">${escapeHtml(label)}</span><div class="impact-bar-track"><i style="width:${(prog[k] / maxProg * 100).toFixed(1)}%;background:${color}" title="${escapeHtml(`${label} ${prog[k]}척`)}"></i></div><span class="impact-bar-val">${formatNumber(prog[k])}척</span></div>`).join('')}</div>
          ${table(['제재 주체', ...SF_PROGRAM.slice(0, 5).map(([, l]) => ({ label: l, align: 'right' }))], auths.map(([a, d]) => `<tr><td>${escapeHtml(SF_AUTH_KO[a] || a)}</td>${SF_PROGRAM.slice(0, 5).map(([k]) => `<td style="text-align:right">${d[k] ? formatNumber(d[k]) : '—'}</td>`).join('')}</tr>`).join(''))}
          ${cumChart ? `<h3 class="expo-h">누적 제재 선박 (2022년 이후, 프로그램별)</h3>${cumChart}<div class="mix-legend">${SF_PROGRAM.slice(0, 4).map(([, label, color]) => `<span><i style="background:${color}"></i>${escapeHtml(label)}</span>`).join('')}</div>` : ''}
          <p class="shipping-note">한 배가 여러 나라에 지정되면 제재 주체별 표에는 각각 세지만, 프로그램별 막대에는 한 번만 셉니다(러시아 → 이란 → 베네수엘라 → 북한 → 테러 순). 지정일은 제재 문서의 가장 이른 날짜. ${escapeHtml(sx.license_ko || '')}</p>`))}
        <p class="shipping-note">출처: <a href="${escapeHtml(sf.kse?.url || '#')}" target="_blank" rel="noopener">KSE Institute</a> · <a href="${escapeHtml(sf.crea?.url || '#')}" target="_blank" rel="noopener">CREA Russia Fossil Tracker</a> · <a href="${escapeHtml(sx.url || '#')}" target="_blank" rel="noopener">OpenSanctions</a> · EIA · UN Comtrade. 매주 월요일 수집(${escapeHtml(formatDate(sf.generated_at))}). KSE와 CREA는 러시아만 다룹니다.${asArray(sf.errors).length ? ` 최근 수집 오류 ${asArray(sf.errors).length}건(이전 값 유지).` : ''}</p>`;
      const hotMount = mount.querySelector('[data-sf-hot]');
      let pickHub = () => {};
      if (hotMount) { hotMount.innerHTML = sfHotspots(hot, stsAct, hotAuto, geo); pickHub = sfHotBind(hotMount, hot, geo); }
      const show = () => {
        mount.querySelectorAll('[data-sf-country-pick]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.sfCountryPick === sfCountry)));
        const slot = mount.querySelector('[data-sf-country]');
        slot.innerHTML = sfCountryView(sfCountry, { sf, hot, flows, reports });
        const crea = slot.querySelector('[data-sf-crea]');
        if (crea) sfCreaBind(crea, sf);
        // 지도와 아래 해역 카드도 고른 나라로 맞춘다.
        const iso = SF_COUNTRIES.find(([k]) => k === sfCountry)[2];
        hotMount.dataset.sfOrigin = iso;
        hotMount.dataset.sfSelected = '';
        pickHub(null);
        hotMount.querySelector(`[data-sf-filter="origin"] button[data-v="${iso}"]`)?.click();
      };
      mount.querySelectorAll('[data-sf-country-pick]').forEach(b => b.addEventListener('click', () => { sfCountry = b.dataset.sfCountryPick; show(); }));
      show();
      mount.querySelector('[data-sf-goto]')?.addEventListener('click', () => {
        globalCargoMode = 'bulk';
        document.querySelector('.dropdown a[data-target="shipping_global"]')?.click();
      });
    }).catch(error => {
      console.error('shadow fleet failed', error);
      if (mount.isConnected) mount.innerHTML = '<p class="shipping-empty">그림자 선대 자료가 아직 없습니다 (매주 월요일 갱신).</p>';
    });
  };

  // Container and bulk share the page: one toggle, a fresh mount per switch
  // (each renderer binds its own listeners once per mount).
  let globalCargoMode = 'container';
  const renderGlobalFlows = (data, root) => {
    flowInsuranceOnly = false;
    root.innerHTML = pageShell('shipping_global', `
      <div class="shipping-observed-type-controls shipping-sim-row gflow-cargo" role="group" aria-label="화물 종류">
        <button type="button" data-gflow-cargo="container">컨테이너</button>
        <button type="button" data-gflow-cargo="bulk">벌크 — 건화물 · 탱커 · LNG</button>
      </div>
      <div data-global-flows></div>`, data);
    const slot = root.querySelector('[data-global-flows]');
    const show = () => {
      root.querySelectorAll('[data-gflow-cargo]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.gflowCargo === globalCargoMode)));
      slot.innerHTML = '<div></div>';
      (globalCargoMode === 'bulk' ? renderBulkFlowsInto : renderGlobalFlowsInto)(slot.firstElementChild);
    };
    root.querySelectorAll('[data-gflow-cargo]').forEach(b => b.addEventListener('click', () => { if (globalCargoMode !== b.dataset.gflowCargo) { globalCargoMode = b.dataset.gflowCargo; show(); } }));
    show();
  };

  const renderIntraAsiaInto = (data, mount) => {
    mount.innerHTML = '<p class="shipping-empty">역내 아시아 관측을 불러오는 중…</p>';
    loadIntraAsia().then(monitor => {
      if (!mount.isConnected) return;
      // Busiest first; no country is singled out.
      const groups = [...asArray(monitor.port_groups)].sort((x, y) => (y.metrics?.container_port_calls?.current_7d_mean || 0) - (x.metrics?.container_port_calls?.current_7d_mean || 0));
      const straits = asArray(monitor.straits);
      // Hubs scoped to the global node split (US West/East) are not intra-Asian.
      const hubs = asArray(monitor.hub_ports).filter(entry => !entry.scope);
      const cascade = data.container_cascade;
      const base = asArray(cascade?.scenarios).find(row => row.id === 'base');
      const local = asArray(cascade?.donor_trades).find(row => row.is_local);
      const calls = entry => entry.metrics?.container_port_calls;
      mount.innerHTML = `
        <div class="shipping-callout"><strong>관측값입니다.</strong> ${escapeHtml(monitor.boundary_ko || '')}${monitor.status === 'partial_with_fallback' ? ` 이번 수집에서 ${asArray(monitor.errors).length}개 계열을 받지 못해 이전 자료를 유지하거나 제외했습니다.` : ''}</div>
        <div class="shipping-kpi-grid">
          ${groups.map(entry => kpi(
            `${entry.name_ko} 컨테이너 기항`,
            `${formatNumber(calls(entry)?.current_7d_mean, 0)}회/일 ${anomalyBadge(entry)}`,
            `전년 대비 ${ratioPct(calls(entry)?.ratio_yoy)} · 직전 4주 대비 ${ratioPct(calls(entry)?.ratio_vs_prior_28d)}`
          )).join('')}
        </div>
        ${panel('PORT CALLS · YEAR ON YEAR', '컨테이너 기항 전년 대비 (주간)', `
          <div class="shipping-chart-wrap"><canvas id="shipping-intra-asia-chart" role="img" aria-label="국가별 주간 컨테이너 기항 전년 대비 변화"></canvas></div>
          ${table(
            ['국가·지역', { label: '최근 7일 기항', align: 'right' }, { label: '전년 대비', align: 'right' }, { label: '직전 4주 대비', align: 'right' }, { label: '수입·수출 (추정, 일평균)', align: 'right' }, { label: '기준일', align: 'right' }],
            groups.map(entry => {
              const m = entry.metrics || {};
              return `<tr>
                <td style="font-weight:500;color:#f1f5f9">${escapeHtml(entry.name_ko)}${staleBadge(entry)}<br><small style="color:#64748b">${escapeHtml(asArray(entry.iso3_codes).join(' · '))}</small></td>
                <td style="text-align:right">${formatNumber(m.container_port_calls?.current_7d_mean, 0)}회/일</td>
                <td style="text-align:right;font-weight:600" class="${ratioTone(m.container_port_calls?.ratio_yoy)}">${ratioPct(m.container_port_calls?.ratio_yoy)}<br>${anomalyBadge(entry)}</td>
                <td style="text-align:right" class="${ratioTone(m.container_port_calls?.ratio_vs_prior_28d)}">${ratioPct(m.container_port_calls?.ratio_vs_prior_28d)}</td>
                <td style="text-align:right">${formatNumber((m.container_import_t?.current_7d_mean || 0) / 1000, 0)}천t · ${formatNumber((m.container_export_t?.current_7d_mean || 0) / 1000, 0)}천t<br><small style="color:#64748b">수출 전년 대비 ${ratioPct(m.container_export_t?.ratio_yoy)}</small></td>
                <td style="text-align:right">${escapeHtml(entry.latest_date || '—')}</td>
              </tr>`;
            }).join('')
          )}
          <p class="shipping-note">주간 합계를 52주 전 같은 주와 비교합니다(PortWatch는 보통 1주가량 늦게 갱신). 음영은 설 연휴 영향 주간(올해나 비교하는 전년 주가 설 전 1주~후 3주)입니다. <strong>이상 신호</strong>는 최근 7일 전년 대비가 지난 1년 주간 전년 대비의 평소 범위(중앙값 ± 2배 변동폭, 설 주간 제외)를 벗어날 때만 붙습니다 — 배지가 없으면 큰 숫자라도 평소 변동 안입니다. 수입·수출 톤은 PortWatch가 선박 흘수로 추정한 값입니다.</p>`,
          badge('관측', 'observed', 'IMF PortWatch AIS 기반'))}
        <div data-trade-mix></div>
        ${hubs.length ? panel('HUB PORTS', '주요 허브 항만 컨테이너 기항', `${table(
          ['항만', { label: '최근 7일 기항', align: 'right' }, { label: '전년 대비', align: 'right' }, { label: '직전 4주 대비', align: 'right' }, { label: '수출 톤 전년 대비', align: 'right' }, { label: '기준일', align: 'right' }],
          hubs.map(entry => {
            const m = entry.metrics || {};
            return `<tr>
              <td style="font-weight:500;color:#f1f5f9">${escapeHtml(entry.name_ko)}${staleBadge(entry)}<br><small style="color:#64748b">${escapeHtml(entry.portname || '')} · ${escapeHtml(entry.iso3 || '')}</small></td>
              <td style="text-align:right">${formatNumber(m.container_port_calls?.current_7d_mean, 1)}회/일</td>
              <td style="text-align:right;font-weight:600" class="${ratioTone(m.container_port_calls?.ratio_yoy)}">${ratioPct(m.container_port_calls?.ratio_yoy)}<br>${anomalyBadge(entry)}</td>
              <td style="text-align:right" class="${ratioTone(m.container_port_calls?.ratio_vs_prior_28d)}">${ratioPct(m.container_port_calls?.ratio_vs_prior_28d)}</td>
              <td style="text-align:right" class="${ratioTone(m.container_export_t?.ratio_yoy)}">${ratioPct(m.container_export_t?.ratio_yoy)}</td>
              <td style="text-align:right">${escapeHtml(entry.latest_date || '—')}</td>
            </tr>`;
          }).join('')
        )}<p class="shipping-note">국가 합계에 묻히는 환적 허브의 변화를 따로 봅니다. 허브의 기항이 국가 전체보다 먼저 줄거나 늘면 병목·환적 이동의 신호일 수 있습니다. 항만 이름이 PortWatch에서 하나로 확인되지 않으면 추측하지 않고 표에서 뺍니다.</p>`,
          badge('관측', 'observed', 'IMF PortWatch AIS 기반')) : ''}
        ${straits.length ? panel('REGIONAL STRAITS', '역내 해협 통항', table(
          ['해협', { label: '통항 (7일 평균)', align: 'right' }, { label: '컨테이너선 선복 (일평균)', align: 'right' }, { label: '선복 전년 대비', align: 'right' }, { label: '직전 4주 대비', align: 'right' }, { label: '기준일', align: 'right' }],
          straits.map(entry => {
            const m = entry.metrics || {};
            return `<tr>
              <td style="font-weight:500;color:#f1f5f9">${escapeHtml(entry.name_ko)}${staleBadge(entry)}<br><small style="color:#64748b">${escapeHtml(entry.portname || entry.portwatch_id || '')}</small></td>
              <td style="text-align:right">${formatNumber(m.transits?.current_7d_mean, 0)}척/일</td>
              <td style="text-align:right">${formatDWT(m.container_capacity_dwt?.current_7d_mean)}</td>
              <td style="text-align:right;font-weight:600" class="${ratioTone(m.container_capacity_dwt?.ratio_yoy)}">${ratioPct(m.container_capacity_dwt?.ratio_yoy)}<br>${anomalyBadge(entry)}</td>
              <td style="text-align:right" class="${ratioTone(m.container_capacity_dwt?.ratio_vs_prior_28d)}">${ratioPct(m.container_capacity_dwt?.ratio_vs_prior_28d)}</td>
              <td style="text-align:right">${escapeHtml(entry.latest_date || '—')}</td>
            </tr>`;
          }).join('')
        ), badge('관측', 'observed', 'IMF PortWatch AIS 기반')) : ''}
        ${base ? panel('MODEL VS OBSERVATION', '봉쇄 시 모델이 예상하는 역내 아시아', `
          <div class="shipping-kpi-grid">
            ${kpi('역내 아시아 투입 선복', formatTeuShort(local?.deployed_teu), '캐스케이딩 모델 기준선')}
            ${kpi('홍해 봉쇄 시 정점 감소 (기본)', formatPct(base.peak_intra_asia_capacity_change_pct, 1), `${formatNumber(base.peak_month)}개월 차 · ${base.recovery_month === null ? '복구 시점 범위 밖' : `${formatNumber(base.recovery_month)}개월 후 복구`}`)}
          </div>
          <p class="shipping-note">대형선이 우회 항로로 빠지면 역내 항로의 선복이 줄어든다는 모델 시나리오입니다. 위 관측의 기항 감소와 같은 단위(TEU 선복 vs 기항 횟수)가 아니므로 방향과 시차만 비교하세요. 시나리오별 곡선은 봉쇄 시뮬레이터 ③단계에 있습니다.</p>
          <button type="button" class="shipping-secondary-control shipping-open-simulator" data-open-simulator="suez">수에즈 봉쇄 시뮬레이션 →</button>`,
          badge('시나리오 추정', 'estimated', '일부 원문 확인 앵커 + 배분 가정')) : ''}`;

      mount.querySelector('[data-open-simulator]')?.addEventListener('click', event => openSimulatorFor(event.currentTarget.dataset.openSimulator));
      renderTradeMixInto(mount.querySelector('[data-trade-mix]'), monitor, data);
      const weeks = asArray(groups[0]?.weekly).slice(-52).map(row => row.week_start);
      if (!weeks.length) return;
      const options = lineChartOptions(value => formatPct(value, 1), { formatTick: value => `${formatNumber(value, 0)}%` });
      options.scales.y.beginAtZero = false;
      const lnyWeeks = new Set(asArray(groups[0]?.weekly).filter(row => row.lny).map(row => row.week_start));
      const shadeHolidays = {
        id: 'shadeLunarNewYear',
        beforeDatasetsDraw(chart) {
          const { ctx, chartArea, scales: { x } } = chart;
          ctx.save();
          ctx.fillStyle = 'rgba(251, 191, 36, 0.10)';
          weeks.forEach((week, i) => {
            if (!lnyWeeks.has(week)) return;
            const half = (x.getPixelForValue(1) - x.getPixelForValue(0)) / 2;
            ctx.fillRect(x.getPixelForValue(i) - half, chartArea.top, half * 2, chartArea.bottom - chartArea.top);
          });
          ctx.restore();
        }
      };
      createChart(mount, 'shipping-intra-asia-chart', {
        type: 'line',
        plugins: [shadeHolidays],
        data: {
          labels: weeks.map(week => week.slice(2)),
          datasets: groups.map((entry, index) => {
            const byWeek = new Map(asArray(entry.weekly).map(row => [row.week_start, row.headline_yoy_pct]));
            return solidLine(entry.name_ko, weeks.map(week => byWeek.get(week) ?? null), INTRA_ASIA_COLORS[index % INTRA_ASIA_COLORS.length]);
          })
        },
        options
      });
    }).catch(() => {
      if (!mount.isConnected) return;
      mount.innerHTML = '<p class="shipping-empty">역내 아시아 관측 자료가 아직 없습니다 (첫 수집 대기). 매일 04:23 KST에 IMF PortWatch에서 갱신됩니다.</p>';
    });
  };

  const renderIntraAsia = (data, root) => {
    root.innerHTML = pageShell('shipping_intra_asia', '<div data-intra-asia></div><div data-intra-asia-fuel style="margin-top:18px"></div>', data);
    renderIntraAsiaInto(data, root.querySelector('[data-intra-asia]'));
    // 이 항로들에서 배가 쓰는 연료 — shipping-bunker.js 가 그린다
    const fuel = root.querySelector('[data-intra-asia-fuel]');
    if (window.ShippingBunker?.renderIntraAsiaPanel) window.ShippingBunker.renderIntraAsiaPanel(fuel);
  };

  // The Northern Sea Route view lives in shipping-arctic.js; this only frames it.
  const renderArctic = (data, root) => {
    root.innerHTML = pageShell('shipping_arctic', '<div id="shipping-arctic-standalone"></div>', data);
    const slot = root.querySelector('#shipping-arctic-standalone');
    if (window.ShippingArctic) window.ShippingArctic.render(slot);
    else slot.innerHTML = '<div class="shipping-error"><strong>북극항로 모듈을 불러오지 못했습니다.</strong></div>';
  };

  // The calculator lives in shipping-regcost.js; this only frames it.
  const renderRegCost = (data, root) => {
    root.innerHTML = pageShell('shipping_regcost', '<div id="shipping-regcost-standalone"></div>', data);
    const slot = root.querySelector('#shipping-regcost-standalone');
    if (window.ShippingRegCost) window.ShippingRegCost.render(slot);
    else slot.innerHTML = '<div class="shipping-error"><strong>규제 비용 모듈을 불러오지 못했습니다.</strong></div>';
  };

  const renderFuelEU = (data, root) => {
    root.innerHTML = pageShell('shipping_fueleu', '<div id="shipping-fueleu-standalone"></div>', data);
    const slot = root.querySelector('#shipping-fueleu-standalone');
    if (window.ShippingFuelEU) window.ShippingFuelEU.render(slot);
    else slot.innerHTML = '<div class="shipping-error"><strong>FuelEU 모듈을 불러오지 못했습니다.</strong></div>';
  };

  // The bunker views live in shipping-bunker.js; this only frames them.
  const renderBunker = target => (data, root) => {
    root.innerHTML = pageShell(target, '<div id="shipping-bunker-standalone"></div>', data);
    const slot = root.querySelector('#shipping-bunker-standalone');
    if (window.ShippingBunker) window.ShippingBunker.render(slot, target);
    else slot.innerHTML = '<div class="shipping-error"><strong>벙커 모듈을 불러오지 못했습니다.</strong></div>';
  };

  // --------------------------------------------------------------- lifecycle

  // 좁은 화면에서 탭 줄은 가로로 스크롤된다. 열려 있는 탭이 화면 밖에 있으면 보이는 자리로 옮긴다.
  const revealActiveTabs = (root) => {
    root.querySelectorAll('.shipping-tabs, .shipping-subtabs').forEach(bar => {
      const active = bar.querySelector('.active');
      if (!active || bar.scrollWidth <= bar.clientWidth) return;
      const offset = active.getBoundingClientRect().left - bar.getBoundingClientRect().left;
      bar.scrollLeft += offset - (bar.clientWidth - active.offsetWidth) / 2;
    });
  };

  const bindTabs = (root) => {
    revealActiveTabs(root);
    root.querySelectorAll('[data-shipping-view]').forEach(button => {
      if (button.dataset.shippingViewBound === 'true') return;
      button.dataset.shippingViewBound = 'true';
      button.addEventListener('click', () => {
        const link = document.querySelector(`.dropdown a[data-target="${button.dataset.shippingView}"]`);
        if (link) link.click();
      });
    });
  };

  const RENDERERS = {
    shipping_fleet: renderFleet,
    shipping_routes: renderRoutes,
    shipping_chokepoints: renderChokepoints,
    shipping_simulator: renderSimulator,
    shipping_intra_asia: renderIntraAsia,
    shipping_global: renderGlobalFlows,
    shipping_exposure: renderExposure,
    shipping_shadow: renderShadowFleet,
    shipping_netzero: renderNetZero,
    shipping_regcost: renderRegCost,
    shipping_carbon: renderCarbon,
    shipping_fueleu: renderFuelEU,
    shipping_arctic: renderArctic,
    shipping_bunker: renderBunker('shipping_bunker'),
    shipping_bunker_cascade: renderBunker('shipping_bunker_cascade'),
    shipping_bunker_trade: renderBunker('shipping_bunker_trade'),
    shipping_bunker_market: renderBunker('shipping_bunker_market')
  };

  const render = async (target, host) => {
    destroyCharts();
    host.scrollTop = 0;
    host.classList.add('shipping-surface');
    host.dataset.shippingTarget = target;
    host.innerHTML = '<div class="shipping-loading"><span></span><p>선복량 데이터를 불러오는 중입니다.</p></div>';

    try {
      const data = await loadShippingData();
      if (host.dataset.shippingTarget !== target) return;
      (RENDERERS[target] || renderFleet)(data, host);
      bindTabs(host);
    } catch (error) {
      console.error('Shipping data load failed:', error);
      host.innerHTML = `
        <div class="shipping-error">
          <strong>해운 데이터를 표시하지 못했습니다.</strong>
          <p>${escapeHtml(error.message)}</p>
          <button type="button" id="shipping-retry">다시 시도</button>
        </div>`;
      host.querySelector('#shipping-retry')?.addEventListener('click', () => render(target, host));
    }
  };

  const unmount = host => {
    destroyCharts();
    if (!host) return;
    host.classList.remove('shipping-surface');
    delete host.dataset.shippingTarget;
    host.innerHTML = '';
  };

  // loadData is exposed so the home 「오늘 신호」 chokepoint tile can read the
  // same snapshot without fetching 1.1 MB a second time -- the promise is
  // memoised here, so whichever screen asks first warms it for the other.
  window.ShippingDashboard = { render, unmount, loadData: loadShippingData };
})();
