"""Dated security events per route. Editorial, not a feed.

Each entry is one thing a named public report says happened. ``as_of`` is when
we last looked; the current operating state is NOT claimed. No entry = nothing
recorded here, which does not mean safe. Capacity and status stay GEM's.
"""
AS_OF = "2026-12-24"

RISKS = {
    "nord-stream-1": [dict(date="2022-09-26", ko="발트해 보른홀름 부근 수중 폭발로 관이 파손됐습니다. 스웨덴·덴마크는 책임자를 특정하지 못한 채 수사를 끝냈습니다.",
                           at=[15.6, 55.5], source="Wikipedia · 2022 Nord Stream pipeline sabotage", url="https://en.wikipedia.org/wiki/2022_Nord_Stream_gas_leaks")],
    "nord-stream-2": [dict(date="2022-09-26", ko="노르트스트림 1과 같은 날 폭발로 파손됐습니다.",
                           at=[15.4, 54.9], source="Wikipedia · 2022 Nord Stream pipeline sabotage", url="https://en.wikipedia.org/wiki/2022_Nord_Stream_gas_leaks")],
    "balticconnector": [dict(date="2023-10", ko="핀란드만 해저 구간에서 누출이 나 가동을 멈췄고, 핀란드 경찰이 외부 행위에 의한 손상으로 수사했습니다.",
                             at=[24.3, 59.65], source="PBS NewsHour (AP)", url="https://www.pbs.org/newshour/politics/finland-police-investigate-undersea-gas-pipeline-leak-as-possible-sabotage")],
    "urengoy-uzhgorod": [dict(date="2025-01-01", ko="러시아–우크라이나 통과 계약이 끝나 우크라이나를 지나는 러시아 가스 수송이 중단됐습니다.",
                              at=[35.27, 51.2], source="Al Jazeera", url="https://www.aljazeera.com/news/2025/1/1/russian-gas-supply-to-europe-via-ukraine-halted-after-transit-deal-expires")],
}

# Reported in 2026 but NOT published: only search excerpts were seen, the
# pages could not be opened, and dates differ between outlets. Read the source,
# fix the date, then move the entry up.
#   druzhba-south    2026-01-27 stop after damage near Brody, April restart
#   cpc              late Nov 2025 SPM-2 mooring damage; 2026-07 and 09 attacks
#   kirkuk-ceyhan    2026-12-14 leak near Al-Fatha, federal line stopped
#   east-west-saudi  2026-09-11 precautionary shutdown after drone attack
