package ci

import (
	"github.com/pyrlyn/ci/pipeline"
	shared "github.com/pyrlyn/ci/steps"
)

// The tests of scripts/build.py. They need python3 and cc from the runner image and no network, so
// they neither fetch grammars nor upload anything; build.yml does that on its own schedule.
// A pull request starts this once, when it is opened or marked ready for review; drafts and later
// pushes start nothing. Comment `/ci` or `run ci` on the pull request to run it for the last commit
// (ci-command.yml). GitHub does not count such a run on the pull request, so `manual-result` copies
// its result to the commit.
workflows: tests: {
	name: "tests"
	on: {
		push: branches: ["main"]
		pull_request: {
			branches: ["main"]
			types:    pipeline.#PullRequestTypes
		}
		workflow_dispatch: null
	}
	permissions: contents: "read"
	concurrency: pipeline.#Concurrency & {#prefix: "tests", #push: "ref"}
	jobs: {
		workflows: pipeline.#Generated
		test: {
			name:              "build script tests"
			if:                pipeline.#NotDraft
			"runs-on":         "ubuntu-latest"
			"timeout-minutes": 10
			steps: [{
				uses: shared.#Actions.checkout.ref
				with: "persist-credentials": false
			}, {
				name: "Unit tests (standard library only)"
				run:  "python3 -m unittest discover -s tests -v"
			}]
		}
		"manual-result": pipeline.#ManualResult & {needs: ["workflows", "test"]}
	}
}
