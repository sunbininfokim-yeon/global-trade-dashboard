import unittest
from tools.ops.ownership_rules import scoped_paths


class PollingScopeTests(unittest.TestCase):
    def test_lobbying_automation_scope_is_exact(self):
        branch = 'codex/lobbying-policy-pipeline-20261105'
        self.assertEqual(scoped_paths(branch), {'_worker.js', '.github/workflows/lobbying_policy_refresh.yml'})
        self.assertFalse(scoped_paths(branch+'-extra'))
        for path in ('New for anti/app.js','New for anti/index.html','.github/workflows/deploy.yml','wrangler.jsonc'):
            self.assertNotIn(path, scoped_paths(branch))

    def test_israel_ci_allows_only_its_independent_validation_workflow(self):
        branch = 'codex/israel-weekly-bars-20261021'
        self.assertEqual(scoped_paths(branch), {'.github/workflows/israel_analysis_validation.yml'})
        self.assertFalse(scoped_paths(branch + '-extra'))
        for path in ('.github/workflows/us_election_polls_refresh.yml',
                     '.github/workflows/deploy.yml', '.github/workflows/ownership_guard.yml',
                     '_worker.js', 'New for anti/app.js', 'New for anti/style.css'):
            self.assertNotIn(path, scoped_paths(branch))

    def test_indonesia_search_allows_worker_connection_without_deployment(self):
        branch = 'codex/policy-indonesia-20261017'
        self.assertEqual(scoped_paths(branch), {'_worker.js'})
        self.assertFalse(scoped_paths(branch + '-extra'))
        for path in ('wrangler.jsonc', 'New for anti/app.js', 'New for anti/index.html',
                     '.github/workflows/deploy.yml', '.github/workflows/ownership_guard.yml'):
            self.assertNotIn(path, scoped_paths(branch))

    def test_manganese_uranium_ui_scope_has_no_deployment_grant(self):
        branch = 'codex/commodity-manganese-uranium'
        self.assertEqual(scoped_paths(branch), {
            'New for anti/index.html', 'New for anti/data.js',
            'New for anti/trade-monthly.js', 'New for anti/app.js', 'New for anti/style.css'})
        self.assertFalse(scoped_paths(branch + '-extra'))
        for path in ('_worker.js', 'wrangler.jsonc', 'New for anti/shipping.js',
                     '.github/workflows/deploy.yml', '.github/workflows/commodity_trade_refresh.yml'):
            self.assertNotIn(path, scoped_paths(branch))

    def test_poll_resilience_only_allows_existing_collector_workflow(self):
        branch='codex/poll-refresh-resilience-20261014'
        self.assertEqual(scoped_paths(branch), {'.github/workflows/us_election_polls_refresh.yml'})
        self.assertFalse(scoped_paths(branch+'-extra'))
        for path in ('.github/workflows/deploy.yml', '_worker.js', 'New for anti/app.js'):
            self.assertNotIn(path,scoped_paths(branch))

    def test_bauxite_ui_grant_is_exact_and_excludes_deployment(self):
        branch='codex/commodity-bauxite-ui'
        self.assertEqual(scoped_paths(branch), {
            'New for anti/index.html','New for anti/data.js',
            'New for anti/trade-monthly.js','New for anti/app.js','New for anti/style.css'})
        self.assertFalse(scoped_paths(branch+'-extra'))
        for path in ('_worker.js','wrangler.jsonc','New for anti/shipping.js',
                     '.github/workflows/deploy.yml','.github/workflows/commodity_trade_refresh.yml'):
            self.assertNotIn(path,scoped_paths(branch))

    def test_polling_card_ui_exception_excludes_deploy_worker_and_app(self):
        branch = 'codex/election-poll-ui-20261014'
        self.assertEqual(scoped_paths(branch), {'New for anti/style.css', 'New for anti/index.html'})
        self.assertFalse(scoped_paths(branch + '-extra'))
        for path in ('New for anti/app.js', '_worker.js', 'wrangler.jsonc',
                     '.github/workflows/deploy.yml', '.github/workflows/us_election_polls_refresh.yml'):
            self.assertNotIn(path, scoped_paths(branch))

    def test_state_research_rules_only_allow_existing_polling_workflow(self):
        branch = 'codex/election-research-rules-20261011'
        self.assertEqual(scoped_paths(branch), {'.github/workflows/us_election_polls_refresh.yml'})
        self.assertFalse(scoped_paths(branch+'-extra'))
        for path in ('.github/workflows/deploy.yml', '.github/workflows/ownership_guard.yml',
                     '.github/workflows/commodity_trade_refresh.yml', 'New for anti/app.js'):
            self.assertNotIn(path, scoped_paths(branch))

    def test_commodity_ops_excludes_auth_ui_and_shared_deployment(self):
        branch = 'codex/commodity-monthly-ops'
        self.assertEqual(scoped_paths(branch), {
            '.github/workflows/commodity_trade_refresh.yml',
            '.github/workflows/commodity_trade_watchdog.yml',
            '.github/workflows/commodity_trade_contracts.yml'})
        self.assertFalse(scoped_paths(branch+'-extra'))
        for path in ('_worker.js', 'wrangler.jsonc', 'New for anti/app.js',
                     '.github/workflows/deploy.yml', '.github/workflows/ownership_guard.yml'):
            self.assertNotIn(path,scoped_paths(branch))

    def test_state_integration_scope_only_allows_polling_workflow(self):
        self.assertEqual(scoped_paths('codex/election-state-integration-20261010'), {
            '.github/workflows/us_election_polls_refresh.yml'})
        self.assertFalse(scoped_paths('codex/election-state-integration-20261010-extra'))

    def test_only_three_exact_workflow_files_are_allowed(self):
        self.assertEqual(scoped_paths('codex/us-polls-deploy'), {
            '.github/workflows/us_election_polls_refresh.yml',
            '.github/workflows/deploy.yml', '.github/workflows/ownership_guard.yml'})

    def test_other_codex_branches_receive_no_exception(self):
        for branch in ('codex/us-poll-seat-scenarios', 'codex/us-polls-deploy-extra',
                       'codex/unrelated', 'cursor/us-polls-deploy', 'main'):
            with self.subTest(branch=branch):
                self.assertFalse(scoped_paths(branch))

    def test_ui_and_other_workflows_are_still_excluded(self):
        permitted = scoped_paths('codex/us-polls-deploy')
        for path in ('New for anti/app.js', 'New for anti/market-microstructure.js',
                     '_worker.js', 'wrangler.jsonc', '.github/workflows/overseas_letf_daily.yml',
                     '.github/workflows/deploy.yml.bak', '.github/workflows/nested/deploy.yml'):
            with self.subTest(path=path):
                self.assertNotIn(path, permitted)

    def test_user_requested_election_ui_exception_is_exact(self):
        self.assertEqual(scoped_paths('codex/usa-election-ui'),
                         {'New for anti/index.html', 'New for anti/style.css'})
        self.assertNotIn('New for anti/app.js', scoped_paths('codex/usa-election-ui'))
        self.assertFalse(scoped_paths('codex/usa-election-ui-extra'))
        self.assertNotIn('.github/workflows/deploy.yml', scoped_paths('codex/usa-election-ui'))

    def test_daily_polling_request_only_allows_collector(self):
        branch = 'codex/us-house-poll-priority-20261008'
        self.assertEqual(scoped_paths(branch), {
            '.github/workflows/us_election_polls_refresh.yml'})
        self.assertFalse(scoped_paths(branch + '-extra'))
        for path in ('New for anti/app.js', '_worker.js', 'wrangler.jsonc',
                     '.github/workflows/ownership_guard.yml', '.github/workflows/deploy.yml',
                     '.github/workflows/overseas_letf_daily.yml'):
            self.assertNotIn(path, scoped_paths(branch))

    def test_monthly_acquisition_scope_does_not_allow_ui_or_deployment(self):
        self.assertEqual(scoped_paths('codex/commodity-monthly-automation'), {
            '_worker.js', '.github/workflows/commodity_trade_refresh.yml',
            '.github/workflows/commodity_trade_watchdog.yml'})
        self.assertFalse(scoped_paths('codex/commodity-monthly-automation-extra'))
        for path in ('New for anti/app.js', 'New for anti/trade-monthly.js',
                     'wrangler.jsonc', '.github/workflows/deploy.yml',
                     '.github/workflows/ownership_guard.yml'):
            self.assertNotIn(path, scoped_paths('codex/commodity-monthly-automation'))

    def test_industry_relations_scope_only_allows_calculators_and_loader(self):
        branch = 'codex/industry-relations-calculators-20261208'
        self.assertEqual(scoped_paths(branch), {
            'New for anti/portfolio.js', 'New for anti/calculator.js', 'New for anti/index.html'})
        self.assertFalse(scoped_paths(branch + '-extra'))


if __name__ == '__main__':
    unittest.main()
