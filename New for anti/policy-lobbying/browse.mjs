export const THEMES = {
  semiconductors: '반도체', critical_minerals: '핵심광물', energy: '에너지',
  data_centers: '데이터센터', automotive: '자동차',
};

export const COUNTRIES = {
  KR:'한국', JP:'일본', CN:'중국', TW:'대만', HK:'홍콩', US:'미국', DE:'독일', FR:'프랑스', GB:'영국', NL:'네덜란드',
  CH:'스위스', SE:'스웨덴', DK:'덴마크', IT:'이탈리아', ES:'스페인', CA:'캐나다', MX:'멕시코', BR:'브라질',
  IN:'인도', IL:'이스라엘', SA:'사우디아라비아', AE:'아랍에미리트', QA:'카타르',
};

export const INDUSTRIES = [
  ['반도체', {theme:'semiconductors'}],
  ['광업·핵심광물', {theme:'critical_minerals'}],
  ['희토류', {mode:'keyword', q:'"rare earth" OR "rare earths" OR neodymium OR dysprosium'}],
  ['배터리', {mode:'keyword', q:'batteries OR "battery manufacturing" OR "battery storage" OR "battery recycling" OR "battery cells" OR "lithium ion"'}],
  ['방산', {mode:'keyword', q:'"defense industrial base" OR "defense procurement" OR "defense production" OR "defense contractors" OR "defense contracting" OR "military equipment" OR "military procurement"'}],
  ['농산물', {mode:'keyword', q:'농산물'}],
  ['데이터센터', {theme:'data_centers'}],
  ['철강', {mode:'keyword', q:'철강'}],
  ['에너지', {theme:'energy'}],
  ['전력', {mode:'keyword', q:'electricity OR "electric power" OR "power generation" OR "power grid" OR "electric grid" OR "power transmission" OR "transmission lines" OR "electric utilities"'}],
  ['신재생에너지', {mode:'keyword', q:'"renewable energy" OR renewables OR "solar energy" OR "solar power" OR "wind energy" OR "wind power" OR "offshore wind" OR geothermal OR hydropower OR biofuels OR "renewable hydrogen"'}],
  ['환경', {mode:'keyword', q:'"environmental regulation" OR "environmental protection" OR "clean air act" OR "clean water act" OR "air pollution" OR "water quality" OR "waste management" OR "hazardous waste" OR PFAS OR "environmental remediation"'}],
  ['제약', {mode:'keyword', q:'pharmaceutical OR pharmaceuticals OR "prescription drugs" OR "drug pricing" OR "drug approval" OR "generic drug" OR "generic drugs" OR biosimilar OR biosimilars OR biologics'}],
  ['자동차', {theme:'automotive'}],
  ['조선', {mode:'keyword', q:'shipbuilding OR shipbuilder OR shipbuilders OR shipyard OR shipyards OR "ship construction" OR "ship repair" OR "naval shipbuilding" OR "vessel construction"'}],
];

export const OTHER_ISSUES = [
  ['쿠팡', {mode:'keyword', q:'Coupang'}],
  ['이란', {mode:'keyword', q:'Iran OR Iranian OR "Islamic Republic of Iran"'}],
  ['팔레스타인', {mode:'keyword', q:'Palestine OR Palestinian OR Palestinians OR Gaza OR "West Bank"'}],
  ['우크라이나–러시아', {mode:'keyword', q:'Ukraine Russia OR "war in Ukraine" OR "Russian invasion of Ukraine" OR "Ukraine war" OR Ukrainian Russian'}],
];

export function keywordPresetLabel(term) {
  return [...INDUSTRIES, ...OTHER_ISSUES].find(([, filters]) => filters.q && filters.q === term)?.[0];
}

export const cardsLeaf = filters => {
  const query = new URLSearchParams(filters);
  return query.size ? 'cards:' + query : 'cards';
};
