// Korean labels for LDA government_entities names (the most frequent ~50 in
// lobby_cards, 2026-12-16). Filters still use the exact LDA string; this only
// changes what is shown. Unknown names fall through unchanged.
const LABELS = {
  'HOUSE OF REPRESENTATIVES': '하원', 'SENATE': '상원',
  'White House Office': '백악관', 'Executive Office of the President (EOP)': '대통령실(EOP)',
  'Natl Security Council (NSC)': '국가안보회의(NSC)', 'Natl Economic Council (NEC)': '국가경제위원회(NEC)',
  'Office of Management & Budget (OMB)': '관리예산처(OMB)', 'Office of Science & Technology Policy (OSTP)': '과학기술정책실(OSTP)',
  'U.S. Trade Representative (USTR)': '무역대표부(USTR)',
  'Commerce, Dept of (DOC)': '상무부', 'Bureau of Industry and Security (BIS)': '산업안보국(BIS)',
  'Bureau of Industry & Security (BIS)': '산업안보국(BIS)', 'Intl Trade Administration (ITA)': '국제무역청(ITA)',
  'Natl Institute of Standards & Technology (NIST)': '표준기술연구소(NIST)',
  'Natl Oceanic & Atmospheric Administration (NOAA)': '해양대기청(NOAA)',
  'Treasury, Dept of': '재무부', 'Internal Revenue Service (IRS)': '국세청(IRS)',
  'State, Dept of (DOS)': '국무부', 'Defense, Dept of (DOD)': '국방부',
  'Army, Dept of (Corps of Engineers)': '육군 공병단', 'Army, Dept of (Other)': '육군부',
  'Energy, Dept of': '에너지부', 'Agriculture, Dept of (USDA)': '농무부', 'U.S. Forest Service': '산림청',
  'Transportation, Dept of (DOT)': '교통부', 'Federal Aviation Administration (FAA)': '연방항공청(FAA)',
  'Health & Human Services, Dept of (HHS)': '보건복지부', 'Centers For Medicare and Medicaid Services (CMS)': '메디케어·메디케이드센터(CMS)',
  'Food & Drug Administration (FDA)': '식품의약국(FDA)', 'Natl Institutes of Health (NIH)': '국립보건원(NIH)',
  'Centers For Disease Control & Prevention (CDC)': '질병통제예방센터(CDC)',
  'Health Resources & Services Administration (HRSA)': '보건자원서비스청(HRSA)',
  'Environmental Protection Agency (EPA)': '환경보호청(EPA)', 'Interior, Dept of (DOI)': '내무부',
  'Homeland Security, Dept of (DHS)': '국토안보부', 'U.S. Customs & Border Protection': '관세국경보호청(CBP)',
  'Federal Emergency Management Agency (FEMA)': '연방재난관리청(FEMA)',
  'Labor, Dept of (DOL)': '노동부', 'Education, Dept of': '교육부', 'Veterans Affairs, Dept of (VA)': '보훈부',
  'Housing & Urban Development, Dept of (HUD)': '주택도시개발부', 'Justice, Dept of (DOJ)': '법무부',
  'Federal Communications Commission (FCC)': '연방통신위원회(FCC)', 'Federal Trade Commission (FTC)': '연방거래위원회(FTC)',
  'Securities & Exchange Commission (SEC)': '증권거래위원회(SEC)', 'Commodity Futures Trading Commission (CFTC)': '상품선물거래위원회(CFTC)',
  'Consumer Financial Protection Bureau (CFPB)': '소비자금융보호국(CFPB)', 'Small Business Administration (SBA)': '중소기업청(SBA)',
  'Natl Aeronautics & Space Administration (NASA)': '항공우주국(NASA)', 'Natl Science Foundation (NSF)': '국립과학재단(NSF)',
  'Federal Energy Regulatory Commission (FERC)': '연방에너지규제위원회(FERC)', 'Nuclear Regulatory Commission (NRC)': '원자력규제위원회(NRC)',
};

export const agencyLabel = name => LABELS[name] || name;
