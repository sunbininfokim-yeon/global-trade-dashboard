"""Narrow, documented workflow scope for the user's polling automation task."""

# The user asked Codex to finish the remaining automation/deploy work on
# 2026-10-06 (T-POLL-DEPLOY-20261005). This exception is tied to one branch
# and three exact files. The user separately requested the election UI on
# 2026-10-06; its two existing shared UI files get an exact branch exception.
POLLING_BRANCH = 'codex/us-polls-deploy'
POLLING_PATHS = frozenset({
    '.github/workflows/us_election_polls_refresh.yml',
    '.github/workflows/deploy.yml',
    '.github/workflows/ownership_guard.yml',
})

ELECTION_UI_BRANCH = 'codex/usa-election-ui'
ELECTION_UI_PATHS = frozenset({'New for anti/index.html', 'New for anti/style.css'})

# User explicitly requested polling and Senate UI on October 14; only these
# two existing shared UI files. No app.js, Worker or workflow permission.
POLL_UI_BRANCH = 'codex/election-poll-ui-20261014'

# User explicitly requested daily polling Actions on 2026-10-08.
# Only the polling collector is in scope; this grants no permission to change
# deploy.yml, merge, dispatch production collection or deploy.
DAILY_POLLING_BRANCH = 'codex/us-house-poll-priority-20261008'
DAILY_POLLING_PATHS = frozenset({
    '.github/workflows/us_election_polls_refresh.yml',
})

# 2026-10-10 user-requested root fix for state-stack/generated-data conflicts.
# The existing polling workflow is the sole workflow exception.
STATE_INTEGRATION_BRANCH = 'codex/election-state-integration-20261010'

# 2026-10-11: user requested rules for subsequent state research and other
# sessions. Include source-only PRs in the existing polling validation hook.
# This allows only that workflow, never deploy.yml or production dispatch.
STATE_RESEARCH_RULES_BRANCH = 'codex/election-research-rules-20261011'

# 2026-10-14 user requested resilient automatic polling collection. Only the
# existing polling workflow; no deployment workflow, Worker, UI or dispatch.
POLL_RESILIENCE_BRANCH = 'codex/poll-refresh-resilience-20261014'

# User requested monthly acquisition and existing Cloudflare-key integration
# on 2026-10-07. No UI, wrangler settings or shared deployment workflow grant.
COMMODITY_BRANCH = 'codex/commodity-monthly-automation'
COMMODITY_PATHS = frozenset({
    '_worker.js',
    '.github/workflows/commodity_trade_refresh.yml',
    '.github/workflows/commodity_trade_watchdog.yml',
})

# 2026-10-12: user requested monthly pipeline hardening, explicitly excluding
# Korea authentication. Only dedicated commodity workflows; no Worker/UI/deploy.
COMMODITY_OPS_BRANCH = 'codex/commodity-monthly-ops'
COMMODITY_OPS_PATHS = frozenset({
    '.github/workflows/commodity_trade_refresh.yml',
    '.github/workflows/commodity_trade_watchdog.yml',
    '.github/workflows/commodity_trade_contracts.yml',
})

# 2026-10-15: user explicitly approved a separate bauxite menu and annual /
# monthly UI. app.js is limited to Guinea ISO fallback and blocking the legacy
# simulated date picker on bauxite (including an already-pending callback).
# Style changes are limited to bauxite phone layout. No Worker, workflow,
# credential or deployment grant.
BAUXITE_UI_BRANCH = 'codex/commodity-bauxite-ui'
BAUXITE_UI_PATHS = frozenset({
    'New for anti/index.html',
    'New for anti/data.js',
    'New for anti/trade-monthly.js',
    'New for anti/app.js',
    'New for anti/style.css',
})

# 2026-10-16: explicit user request for manganese ore/concentrate and uranium.
# Same five UI paths only; app.js changes are limited to ISO fallbacks and
# disabling mock dates for observed-only products, CSS to those phone layouts.
# No Worker, workflow, credential or deployment permission.
MN_URANIUM_BRANCH = 'codex/commodity-manganese-uranium'
MN_URANIUM_PATHS = BAUXITE_UI_PATHS

# 2026-10-18: user clarified Codex builds the IDN search connection and Claude
# deploys. Only the IDN handler import and dispatch in the shared Worker.
# No deployment, US route, shared navigation or workflow permission.
IDN_SEARCH_BRANCH = 'codex/policy-indonesia-20261017'
IDN_SEARCH_PATHS = frozenset({'_worker.js'})


# 2026-10-21: user delegated the Israel test CI decision. Only a separate
# read-only validation workflow; no US collection or deployment changes.
ISRAEL_CI_BRANCH = 'codex/israel-weekly-bars-20261021'
ISRAEL_CI_PATHS = frozenset({'.github/workflows/israel_analysis_validation.yml'})


def scoped_paths(branch):
    # User-requested calculator integration and cache busting for its two scripts.
    if branch == 'codex/industry-relations-calculators-20261208':
        return frozenset({'New for anti/portfolio.js', 'New for anti/calculator.js', 'New for anti/index.html'})
    # User requested recovery of the existing pre-open automation on 2026-11-10.
    if branch == 'codex/us-kr-preopen-recovery-20261110':
        return frozenset({'_worker.js', '.github/workflows/us_kr_direction_preopen.yml'})
    # 2026-11-05: user explicitly requested lobbying implementation and automatic
    # pipeline connection. Exact new workflow and Worker dispatch only.
    if branch == 'codex/lobbying-policy-pipeline-20261105':
        return frozenset({'_worker.js', '.github/workflows/lobbying_policy_refresh.yml'})
    # User requested automatic coverage of additional regions on 2026-10-24.
    if branch == 'codex/idn-region-collector-pin-20261024':
        return frozenset({'.github/workflows/sync-indonesia-policy.yml'})
    return {POLLING_BRANCH: POLLING_PATHS, ELECTION_UI_BRANCH: ELECTION_UI_PATHS,
            POLL_UI_BRANCH: ELECTION_UI_PATHS,
            DAILY_POLLING_BRANCH: DAILY_POLLING_PATHS,
            STATE_INTEGRATION_BRANCH: DAILY_POLLING_PATHS,
            STATE_RESEARCH_RULES_BRANCH: DAILY_POLLING_PATHS,
            POLL_RESILIENCE_BRANCH: DAILY_POLLING_PATHS,
            COMMODITY_BRANCH: COMMODITY_PATHS,
            COMMODITY_OPS_BRANCH: COMMODITY_OPS_PATHS,
            BAUXITE_UI_BRANCH: BAUXITE_UI_PATHS,
            MN_URANIUM_BRANCH: MN_URANIUM_PATHS,
            IDN_SEARCH_BRANCH: IDN_SEARCH_PATHS,
            ISRAEL_CI_BRANCH: ISRAEL_CI_PATHS,
            # User explicitly requested Mac-to-Actions collection switch on 2026-10-21.
            'codex/idn-actions-20261021': frozenset({'.github/workflows/sync-indonesia-policy.yml'})}.get(branch, frozenset())
