# Quality gates for FSx-for-ONTAP-App-Modernization-Patterns.
#
# Three invariants this file exists to hold:
#
# 1. Every target is declared in .PHONY. A target named after a directory that
#    exists on disk (docs, templates, scripts) is otherwise treated by make as an
#    up-to-date file, so make prints "up to date" and never runs the recipe.
# 2. Path lists live in variables here and CI calls these targets, so local and
#    CI cannot end up inspecting different trees.
# 3. A gate whose tool is missing fails. A skipped check that reports success is
#    indistinguishable from a check that passed.
#
# Never read a gate's result off a pipe: `make all | tail` returns tail's status.
# Use `make all > /tmp/all.log 2>&1; echo $?`.
#
# Tools resolve from .venv when it exists, otherwise from PATH.
VENV       := .venv
VENV_BIN   := $(VENV)/bin
tool        = $(if $(wildcard $(VENV_BIN)/$(1)),$(VENV_BIN)/$(1),$(shell command -v $(1) 2>/dev/null))
PYTHON     := $(if $(wildcard $(VENV_BIN)/python),$(VENV_BIN)/python,python3)
RUFF       := $(call tool,ruff)
CFN_LINT   := $(call tool,cfn-lint)
RUFF_PINNED := $(shell sed -n 's/^ruff==//p' requirements-dev.txt)

PY_PATHS   := tools scripts
CAND_VENV  := .venv-candidates
MD_GLOBS   := "**/*.md"
AI_STYLE_PATHS := AGENTS.md README.md README.en.md docs/
# Recursive on purpose: a one-level glob such as templates/*.yaml silently drops a
# template placed one directory deeper, and cfn-lint then exits 0 having checked nothing.
CFN_TEMPLATES = $(shell test -d templates && find templates -type f \( -name '*.yaml' -o -name '*.yml' \) | sort)
CFN_GUARD_RULES = $(shell test -d guard && find guard -type f -name '*.guard' | sort)
SH_FILES   = $(shell git ls-files --cached --others --exclude-standard -- '*.sh' | sort)

define need
	@command -v $(1) >/dev/null 2>&1 || { \
		echo "error: $(1) is not installed, so this gate would check nothing."; \
		echo "       Install it: $(2)"; \
		exit 1; \
	}
endef

.DEFAULT_GOAL := help

.PHONY: help
help: ## このファイルのターゲット一覧
	@grep -hE '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

.PHONY: install
install: ## .venv を作り requirements-dev.txt の固定版を導入
	@test -d $(VENV) || python3 -m venv $(VENV)
	$(VENV_BIN)/python -m pip install --upgrade pip
	$(VENV_BIN)/python -m pip install -r requirements-dev.txt

.PHONY: python
python: ## ruff の lint と format 検査（未導入・版違いは失敗）
	@test -n "$(RUFF)" || { echo "error: ruff is not installed. Run: make install"; exit 1; }
	@reported=$$($(RUFF) --version) || { echo "error: $(RUFF) does not run"; exit 1; }; \
	case "$$reported" in \
		"ruff $(RUFF_PINNED)") ;; \
		*) echo "error: $(RUFF) reports '$$reported', pinned is $(RUFF_PINNED). Run: make install"; exit 1;; \
	esac
	$(RUFF) check $(PY_PATHS)
	$(RUFF) format --check $(PY_PATHS)

.PHONY: markdown
markdown: ## markdownlint（未導入は失敗）
	$(call need,markdownlint-cli2,npm install -g markdownlint-cli2@0.22.1)
	markdownlint-cli2 $(MD_GLOBS)

.PHONY: headings
headings: ## 日本語の節見出しが体言止めか（本検査の前に自己テスト）
	@$(PYTHON) tools/check_heading_style.py --selftest >/dev/null
	$(PYTHON) tools/check_heading_style.py

.PHONY: role-labels
role-labels: ## ラベルが職種名を名乗っていないか（自己テストの後に走査）
	@$(PYTHON) tools/check_role_labels.py --selftest >/dev/null
	$(PYTHON) tools/check_role_labels.py

.PHONY: ai-style
ai-style: ## AI 調の兆候を検査（fail tier で落とす）
	@$(PYTHON) tools/ai_style_rules.py --selftest >/dev/null
	@$(PYTHON) tools/ai_style_rules.py $(AI_STYLE_PATHS) --summary
	$(PYTHON) tools/ai_style_rules.py $(AI_STYLE_PATHS) --fail

.PHONY: diagram-fonts
diagram-fonts: ## 図のラベルが可読性の下限を満たすか
	@$(PYTHON) tools/check_diagram_fonts.py --selftest >/dev/null
	$(PYTHON) tools/check_diagram_fonts.py

.PHONY: diagram-flow
diagram-flow: ## 図が右と下へ読めるか、ラベルがアイコンの下にあるか
	@$(PYTHON) tools/check_diagram_flow.py --selftest >/dev/null
	$(PYTHON) tools/check_diagram_flow.py

.PHONY: table-sums
table-sums: ## 表の小計・合計が行の和と一致するか（sum-check マーカー付きの表のみ）
	@$(PYTHON) tools/check_table_sums.py --selftest >/dev/null
	$(PYTHON) tools/check_table_sums.py

.PHONY: shell
shell: ## shellcheck（未導入は失敗。対象 0 本ならその旨を出す）
	$(call need,shellcheck,brew install shellcheck)
	@if [ -z "$(SH_FILES)" ]; then echo "shell: 0 script(s) tracked"; else shellcheck $(SH_FILES); fi

.PHONY: cfn
cfn: ## cfn-lint と cfn-guard（templates/ 配下を再帰で走査）
	@test -n "$(CFN_LINT)" || { echo "error: cfn-lint is not installed. Run: make install"; exit 1; }
	$(call need,cfn-guard,brew install cloudformation-guard)
	@if [ -z "$(CFN_TEMPLATES)" ]; then \
		echo "cfn: 0 template(s) under templates/"; \
	else \
		$(CFN_LINT) $(CFN_TEMPLATES) || exit 1; \
		test -n "$(CFN_GUARD_RULES)" || { echo "error: templates exist but guard/*.guard has no rules"; exit 1; }; \
		for t in $(CFN_TEMPLATES); do cfn-guard validate --data $$t --rules guard/ --show-summary fail || exit 1; done; \
	fi

.PHONY: lint
lint: markdown headings role-labels ai-style table-sums diagram-fonts diagram-flow python shell cfn ## 文書と Python・シェル・CFn の静的検査

.PHONY: audit
audit: secrets ## 公開物の監査（命名・中立性・PII）と gitleaks
	@$(PYTHON) tools/audit_public_output.py --selftest >/dev/null
	$(PYTHON) tools/audit_public_output.py

.PHONY: secrets
secrets: ## gitleaks で作業ツリーを走査（履歴全体は gitleaks workflow）
	$(call need,gitleaks,brew install gitleaks)
	gitleaks dir . --config .gitleaks.toml --redact --exit-code 1 --no-banner

.PHONY: app-modern
app-modern: ## app/modern のビルドと単体テスト（dotnet SDK 10 必須。未導入・版違いは失敗）
	$(call need,dotnet,https://dotnet.microsoft.com/download/dotnet/10.0)
	@dotnet --version | grep -q '^10\.' || { echo "error: dotnet SDK 10 is required, found $$(dotnet --version)"; exit 1; }
	dotnet build app/modern/DocIntake.sln -c Release --nologo
	dotnet test app/modern/DocIntake.sln -c Release --no-build --nologo
.PHONY: app-candidate-b
app-candidate-b: ## app/candidate-b の mvn test（JDK 21 必須。未導入・版違いは失敗）
	$(call need,mvn,brew install maven)
	@java -version 2>&1 | grep -Eq 'version "21\.' || { echo "error: a JDK 21 runtime is required for app/candidate-b (java -version must report 21.x)."; exit 1; }
	mvn -B -q -f app/candidate-b/pom.xml test

.PHONY: app-candidates-python
app-candidates-python: ## app/candidate-c と candidate-c-rest の pytest（専用 venv に固定版を導入）
	@test -x $(CAND_VENV)/bin/pip || { rm -rf $(CAND_VENV); python3 -m venv $(CAND_VENV); }
	$(CAND_VENV)/bin/python -m pip install --quiet -r app/candidate-c/requirements-dev.txt -r app/candidate-c-rest/requirements-dev.txt
	PYTHONPATH=app/candidate-c/src $(CAND_VENV)/bin/python -m pytest -q -p no:cacheprovider app/candidate-c/tests
	PYTHONPATH=app/candidate-c-rest/src $(CAND_VENV)/bin/python -m pytest -q -p no:cacheprovider app/candidate-c-rest/tests

.PHONY: links
links: ## 内部リンクの解決
	$(PYTHON) tools/check_links.py
.PHONY: design-map
design-map: ## 設計マップの行が記録と一致し、日英の構造とリンク先が揃っているか（自己テストの後に走査）
	@$(PYTHON) tools/check_design_map.py --selftest >/dev/null
	$(PYTHON) tools/check_design_map.py

# Not part of `ci` or `all`: it needs the network, gh, and a pushed pull request.
.PHONY: pr-verify
pr-verify: ## PR の head SHA に対する CI の合否（PR=<番号> 必須、WAIT=<秒> 任意）
	@case "$(PR)" in ''|*[!0-9]*) echo "error: PR is required and must be a number. Run: make pr-verify PR=<number>"; exit 1;; esac
	$(PYTHON) tools/pr_verify.py --pr "$(PR)" $(if $(WAIT),--wait "$(WAIT)")

# Test directories live here so a tests/ directory not listed runs nowhere; check_test_coverage.py
# (last line of the test target) fails when a test file on disk is not reached by this target.
TEST_DIRS := scripts/tests
PY_UNITTEST := tools.test_ai_style scripts.tests.test_estimate scripts.tests.test_readonly_scripts \
               scripts.tests.test_reuse_permutations scripts.tests.test_probe_merge \
               scripts.tests.test_no_stub_scripts scripts.tests.test_pr_verify \
               scripts.tests.test_check_make_targets scripts.tests.test_check_table_sums \
               scripts.tests.test_check_inbound_probes \
               scripts.tests.test_measure_ssm_run scripts.tests.test_measure_ship_build \
               scripts.tests.test_measure_standalone_probe scripts.tests.test_measure_pairs \
               scripts.tests.test_measure_worker scripts.tests.test_measure_windows_scripts \
               scripts.tests.test_measure_lambda_invoke \
               scripts.tests.test_fetch_prices scripts.tests.test_help_is_safe

.PHONY: test
test: ## 検出器の unittest、スクリプトの単体テスト、ガード・フック・シェルの自己テスト
	# Static-analysis and detector self-tests
	$(PYTHON) -m unittest $(PY_UNITTEST)
	$(PYTHON) scripts/guard_irreversible_ops.py --selftest
	$(PYTHON) tools/audit_public_output.py --selftest
	# cfn-guard negative tests: each guard/tests fixture fails exactly its own rule
	$(PYTHON) guard/tests/run_guard_negatives.py
	# AIMF hook self-tests
	$(PYTHON) scripts/aimf/check-hook-wiring.py --selftest
	$(PYTHON) scripts/aimf/block_direct_atx.py --selftest
	$(PYTHON) scripts/aimf/hook_canary.py --selftest
	# Sample-app and probe self-tests (no .NET build here)
	$(PYTHON) scripts/probe_peer.py --selftest
	$(PYTHON) scripts/make-seed.py --selftest
	# Shell dry-run tests (deploy / run-atx / block_direct_atx / check-no-locking / integration-clone)
	bash scripts/tests/dryrun_shell_tests.sh
	# Failure-path mock tests: a failed aws / curl / git / gitleaks call never reads as success
	bash scripts/tests/failure_path_tests.sh
	# Stub detector: each external script's real-mode path makes at least one real aws / curl / ...
	# call, and no real-mode runner call (run / step) is handed echo, printf or an echo-only function
	$(PYTHON) scripts/tests/check_no_stub_scripts.py
	# --help safety: every script under scripts/ answers --help / -h with usage and an unknown option
	# with exit 2, calls no external tool (stubs first on PATH) and leaves no file outside a temp dir
	$(PYTHON) scripts/tests/check_help_is_safe.py
	# Every test file on disk must be reached by this target
	$(PYTHON) scripts/tests/check_test_coverage.py

.PHONY: drift
drift: ## 文書が挙げる make ターゲットが Makefile に実在するか（自己テストの後に走査）
	@$(PYTHON) tools/check_make_targets.py --selftest >/dev/null
	$(PYTHON) tools/check_make_targets.py

.PHONY: inbound-probes
inbound-probes: ## 他リポジトリが pin した文字列が指定の文書にちょうど 1 回あるか（自己テストの後に走査）
	@$(PYTHON) tools/check_inbound_probes.py --selftest >/dev/null
	$(PYTHON) tools/check_inbound_probes.py

# Not part of `ci` or `all`: it needs the network and gh. It rewrites docs/agent/inbound-probe-contract.txt
# from the contracts sibling repositories publish, and writes nothing when a sibling's answer is undetermined.
.PHONY: inbound-probes-refresh
inbound-probes-refresh: ## 兄弟リポジトリの公開契約を読み直して契約ファイルを更新（gh とネットワーク必須）
	$(PYTHON) tools/check_inbound_probes.py --refresh

.PHONY: deps-audit
deps-audit: ## 依存の既知脆弱性スキャン（Python: pip-audit、.NET: dotnet list --vulnerable。検出で失敗）
	@test -n "$(call tool,pip-audit)" || { echo "error: pip-audit is not installed. Run: make install"; exit 1; }
	@# Python: scan every pinned requirements file. pip-audit exits non-zero on a finding.
	$(call tool,pip-audit) -r requirements-dev.txt --progress-spinner off
	$(call tool,pip-audit) -r app/candidate-c/requirements-dev.txt --progress-spinner off
	$(call tool,pip-audit) -r app/candidate-c-rest/requirements-dev.txt --progress-spinner off
	@# .NET: dotnet exits 0 even when it lists vulnerabilities. The vulnerable-package
	@# table prints each affected package on a line beginning with '>', which never
	@# appears in the "has no vulnerable packages" output, so fail on any such line.
	$(call need,dotnet,https://dotnet.microsoft.com/download/dotnet/10.0)
	@dotnet restore app/modern/DocIntake.sln --nologo >/dev/null
	@out=$$(dotnet list app/modern/DocIntake.sln package --vulnerable --include-transitive 2>&1); \
	echo "$$out"; \
	if echo "$$out" | grep -qE '^[[:space:]]*>'; then \
		echo "error: vulnerable NuGet package(s) reported above"; exit 1; \
	fi

.PHONY: ci
ci: lint audit links design-map drift inbound-probes deps-audit app-modern app-candidate-b app-candidates-python test ## CI が呼ぶ集約ターゲット

.PHONY: all
all: ci ## コミット前のゲート（ci と同じ）

# Called by a local supervisor script that runs each repository's gates. Do not call that
# script from here: it calls this target, so doing both recurses until the timeout.
# Same gates as `ci` without the language builds (dotnet, mvn, candidate venvs) and deps-audit,
# which needs the network. `make ci` stays the full pre-commit gate.
.PHONY: cross-repo-agent
cross-repo-agent: lint audit links design-map drift inbound-probes test ## ローカルの supervisor が呼ぶゲート（ビルドとネットワーク依存を除く ci）
	@mkdir -p docs/agent/notifications
	@echo "cross-repo-agent: gates passed."
