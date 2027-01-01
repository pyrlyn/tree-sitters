package ci

import (
	"github.com/pyrlyn/ci/pipeline"
	shared "github.com/pyrlyn/ci/steps"
)

// Runs on pull requests next to tests.yml; build.yml runs on its own schedule.
// A pull request starts this once, when it is opened or marked ready for review; drafts and later
// pushes start nothing. Comment `/ci` or `run ci` on the pull request to run it for the last commit
// (ci-command.yml). GitHub does not count such a run on the pull request, so `manual-result` copies
// its result to the commit.
workflows: sonarcloud: {
	name: "SonarCloud"
	on: {
		push: branches: ["main"]
		pull_request: {
			branches: ["main"]
			types:    pipeline.#PullRequestTypes
		}
		workflow_dispatch: null
	}
	permissions: contents: "read"
	concurrency: pipeline.#Concurrency & {#prefix: "sonar", #push: "ref", "cancel-in-progress": "${{ github.event_name != 'push' }}"}
	jobs: {
		analysis: {
			// Fork and Dependabot PRs do not receive the organization token. Never use pull_request_target.
			if:                "github.actor != 'dependabot[bot]' && (github.event_name != 'pull_request' || (github.event.pull_request.head.repo.full_name == github.repository && github.event.pull_request.user.login != 'dependabot[bot]' && !github.event.pull_request.draft))"
			"runs-on":         "ubuntu-latest"
			"timeout-minutes": 20
			steps: [{
				uses: shared.#Actions.checkout.ref
				with: {
					"fetch-depth":         0
					"persist-credentials": false
				}
			}, {
				name: "Run the tests and collect coverage"
				run: """
					python3 -m venv "$RUNNER_TEMP/coverage-venv"
					python="$RUNNER_TEMP/coverage-venv/bin/python"
					"$python" -m pip install --quiet --disable-pip-version-check coverage==7.10.6
					"$python" -m coverage run -m unittest discover -s tests
					"$python" -m coverage report --show-missing
					"$python" -m coverage xml
					"""
			}, {
				name: "SonarCloud scan"
				uses: shared.#Actions.sonar.ref
				env: SONAR_TOKEN: "${{ secrets.SONAR_TOKEN }}"
			}]
		}
		"manual-result": pipeline.#ManualResult & {needs: ["analysis"]}
	}
}
