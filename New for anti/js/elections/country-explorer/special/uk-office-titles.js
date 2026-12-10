// 영국 의회 Members API 직책명(영문 공식 명칭)을 화면용 한국어로 옮긴다.
// 모르는 직책은 영문 그대로 둔다. 원문은 호출하는 쪽이 툴팁으로 남긴다.
const PORTFOLIO = {
    'Business, Innovation, Science and Trade': '산업통상',
    Defence: '국방',
    'Digital, Culture, Media and Sport': '디지털·문화·미디어·체육',
    Education: '교육',
    'Energy Security and Net Zero': '에너지안보·탄소중립',
    'Environment, Food and Rural Affairs': '환경·식품·농촌',
    'Foreign, Commonwealth and Development Affairs': '외무·영연방·개발',
    'Health and Social Care': '보건사회복지',
    'Housing, Communities and Local Government': '주택·지역사회·지방정부',
    Justice: '법무',
    'Northern Ireland': '북아일랜드',
    Scotland: '스코틀랜드',
    Transport: '교통',
    Wales: '웨일스',
    'Work and Pensions': '노동연금',
};
const EXACT = {
    'Prime Minister and First Lord of the Treasury': '총리',
    'First Secretary of State, Chancellor of the Duchy of Lancaster, and Minister for the Cabinet Office': '제1국무장관·내각부 장관',
    'Chancellor of the Exchequer': '재무장관',
    'Foreign Secretary': '외무·영연방·개발장관',
    'Home Secretary': '내무장관',
    'Secretary of State for Defence': '국방장관',
    'Lord Chancellor and Secretary of State for Justice': '대법관 겸 법무장관',
    'Parliamentary Secretary to the Treasury (Chief Whip)': '여당 원내총무',
    'Leader of the House of Lords and Lord Privy Seal': '상원 원내대표 겸 국새상서',
    'Lord President of the Council and Leader of the House of Commons': '추밀원 의장 겸 하원 원내대표',
    'Minister for Women and Equalities': '여성·평등장관',
    'Chief Secretary to the Treasury': '재무부 수석정무장관',
    'Attorney General': '법무총감',
    'Minister of State (Cabinet Office) (Jointly with the Foreign, Commonwealth and Development Office)': '내각부 국무장관(외무부 겸임)',
    'Minister of State (Cabinet Office) (Jointly with the Department for Business, Innovation, Science and Technology)': '내각부 국무장관(산업과학기술부 겸임)',
    'Minister of State (Housing, Communities and Local Government)': '주택 담당 국무장관',
    'Leader of HM Official Opposition': '제1야당 대표',
    'Opposition Chief Whip (Commons)': '제1야당 하원 원내총무',
    'Shadow Chief Whip (Lords)': '제1야당 상원 원내총무',
    'Shadow Minister (Policy Renewal and Development)': '그림자 정책쇄신·개발 장관',
    'Shadow Minister without Portfolio': '그림자 무임소장관',
    'Shadow Chancellor of the Duchy of Lancaster': '그림자 랭커스터 공작령 장관',
};
const SIMPLE = ['Chancellor of the Exchequer', 'Chief Secretary to the Treasury', 'Home Secretary',
    'Leader of the House of Commons', 'Leader of the House of Lords', 'Minister for Women and Equalities'];
const SIMPLE_KO = ['재무장관', '재무부 수석정무장관', '내무장관', '하원 원내대표', '상원 원내대표', '여성·평등장관'];

export const ukOfficeTitleKo = (title) => {
    const text = String(title || '').trim();
    if (EXACT[text]) return EXACT[text];
    const state = text.match(/^(Shadow )?Secretary of State for (.+)$/);
    if (state && PORTFOLIO[state[2]]) return `${state[1] ? '그림자 ' : ''}${PORTFOLIO[state[2]]}장관`;
    const shadow = text.match(/^Shadow (.+)$/);
    if (shadow && SIMPLE.includes(shadow[1])) return `그림자 ${SIMPLE_KO[SIMPLE.indexOf(shadow[1])]}`;
    return text;
};
