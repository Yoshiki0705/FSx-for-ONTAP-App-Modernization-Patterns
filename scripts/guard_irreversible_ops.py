#!/usr/bin/env python3
"""Block an agent from unilaterally enabling immutability (WORM) features.

WHY THIS EXISTS
---------------
On 2026-08-06 an AI agent working in this repository created an Amazon FSx for NetApp
ONTAP SnapLock audit log volume in order to verify a documented claim. It did not ask
which retention period to use, and it read the relevant warning only *after* the
operation failed to reverse.

One 128 MiB volume made the volume, its storage virtual machine, and **the entire file
system** undeletable for six months. The agent had also already set privileged delete to
`PERMANENTLY_DISABLED`, which closed the only remaining escape route. The verification it
was performing produced no usable finding.

The general lesson is not about SnapLock. It is this:

    A feature whose stated purpose is to remove your ability to delete data must never
    be enabled by an agent acting on its own judgement.

Such a feature working correctly is indistinguishable from an outage you caused. There is
no rollback, no support escalation that reliably helps, and the blast radius is routinely
wider than the resource you named in the call.

WHAT THIS DOES
--------------
Reads a Kiro PreToolUse hook payload on stdin, extracts the command, and exits 2 (block)
when the command both (a) touches an immutability or terminal-state feature and (b) is
mutating. Read-only inspection is always allowed, because refusing to let an agent *look*
would just push it toward guessing.

Exit codes: 0 allow, 2 block (stderr is shown to the agent).

SELF-TEST
---------
Run `python3 guard_irreversible_ops.py --selftest`. It covers all three verdicts — block
(exit 2), ask (exit 0 plus a permissionDecision payload on stdout), and allow (exit 0,
silent) — because a guard that only proves it blocks has not shown that it lets ordinary
work through, and over-blocking is what gets guards switched off.

The cases live in this file rather than
in a separate harness for a concrete reason: once the guard is wired to a hook, **passing a
sample locking command on the command line gets the test run itself blocked.** That happened
during development. Keeping the cases inside the module means verifying the guard never
requires a matching string to cross the shell — and the alternative, rewriting the sample to
slip past the pattern, is exactly the bypass this guard exists to prevent.

REUSE
-----
Stdlib only, no repository-specific assumptions. Copy it into any project and wire it to
a PreToolUse hook. Extend IMMUTABILITY_PATTERNS as you meet new features; the categories
matter more than the exact list.
"""

from __future__ import annotations

import functools
import json
import os
import re
import shlex
import subprocess
import sys

# Features that deliberately remove the ability to delete, or that latch into a state with
# no documented return path. Grouped by service so the block message can name the risk.
IMMUTABILITY_PATTERNS: dict[str, list[str]] = {
    "FSx for ONTAP SnapLock": [
        r"snaplock",
        r"AuditLogVolume",
        r"PrivilegedDelete",
        r"SnaplockType",
        r"VolumeAppendModeEnabled",
        r"audit-logs",
    ],
    # Snapshot locking (Tamperproof Snapshot) is the same lock-in class as SnapLock and is
    # easy to miss, because it applies to volumes that are *not* SnapLock volumes and has no
    # AWS API parameter — so no IAM condition key or console warning can gate it. Enabling it
    # cannot be undone until every locked snapshot expires, and the volume cannot be deleted
    # until then.
    "Snapshot locking / Tamperproof Snapshot": [
        r"snapshot[-_]locking[-_]enabled",
        r"snaplock[-_]expiry[-_]time",
        r"modify-snaplock-expiry-time",
        r"snapshot\s+policy\s+create",
        r"retention[-_]period\d*",
        r"snapmirror\s+policy\s+add-rule",
    ],
    "S3 Object Lock": [
        r"object-lock",
        r"ObjectLock(?:Configuration|Retention|LegalHold)?",
        r"put-object-retention",
        r"put-object-legal-hold",
    ],
    "S3 Glacier Vault Lock": [
        r"initiate-vault-lock",
        r"complete-vault-lock",
    ],
    "AWS Backup Vault Lock": [
        r"backup-vault-lock",
        r"put-backup-vault-lock-configuration",
        r"ChangeableForDays",
    ],
    "EBS snapshot lock": [
        r"lock-snapshot",
        r"CoolOffPeriod",
    ],
    "Terminal / permanently-disabled states": [
        r"PERMANENTLY_DISABLED",
        r"permanently[-_]disabled",
    ],
}

# Verbs that change state. An immutability pattern alone is not enough to block, or the
# guard would stop an agent from reading the state it needs in order to ask a good question.
#
# The CLI verb is anchored to its command position on purpose. An unanchored `lock-` also
# matches inside `get-object-lock-configuration`, which turned a read into a block during
# testing — exactly the over-blocking that trains people to disable a guard.
MUTATING = re.compile(
    r"""(?xi)
    \baws\s+[\w-]+\s+
      (?:create|update|put|modify|delete|initiate|complete|lock|enable|associate|tag)-
  | -X\s*(?:POST|PATCH|PUT|DELETE)
  | --method\s*(?:POST|PATCH|PUT|DELETE)
  # A helper script that takes the REST verb as an argument (`ontap.py PATCH /api/...`) is as
  # mutating as curl -X PATCH. Without this line such a call passed every BLOCK pattern.
  | \b(?:POST|PATCH|PUT|DELETE)\s+['"]?/api/
  # The same helper can take the path without the /api prefix (`ontap.py PATCH /storage/...`),
  # which passed this check after the line above was added. The verb is matched in upper case
  # only, as a helper's argument is written, so prose such as "put /tmp/x" stays out.
  | (?-i:\b(?:POST|PATCH|PUT|DELETE))\s+['"]?/\w
  # ONTAP CLI. The verb must sit within two words of the object and be followed by a flag.
  # Real invocations carry flags - `volume delete` alone is not a complete ONTAP command, it
  # needs -vserver and -volume - and prose does not.
  #
  # Two words rather than one, because `volume snapshot policy create` exists. The `[\w-]*`
  # after the verb is for `modify-snaplock-expiry-time`, where the hyphenated tail follows the
  # verb with no space. Both were caught by the case table when a tighter version silently
  # stopped blocking them: **loosening a guard has to be measured in the direction that still
  # has to fail**, not only in the direction being relaxed.
  #
  # The looser form was `[\w\s-]*?` between object and verb, which let arbitrary words
  # intervene, so **prose describing the feature matched as if it were a command.** Writing a
  # pull request body about an audit log volume that cannot be deleted was blocked by this
  # guard. A guard that blocks documentation about the hazard it guards gets switched off, and
  # then it guards nothing.
  | \b(?:volume|vserver|snapmirror)(?:\s+[\w-]+){0,2}?\s+
      (?:create|modify|delete|add-rule)[\w-]*\s+-\w
  # The `snaplock` command directory itself: `snaplock log create` sets the audit log retention
  # (the parameter that locked the whole file system on 2026-08-06, and that the AWS API cannot
  # set) and `snaplock compliance-clock initialize` cannot be undone. Neither starts with
  # `volume`, so the line above never saw them. Flag required, as above, so prose stays allowed.
  | \bsnaplock\s+[\w-]+(?:\s+[\w-]+)?\s+(?:create|initialize|modify|delete)[\w-]*\s+-\w
    """
)

BLOCK_MESSAGE = """\
BLOCKED: this command enables or alters an immutability / terminal-state feature.

  Feature area : {areas}
  Matched      : {matches}

An agent must not decide this on its own. These features work by removing the ability to
delete, so a mistake cannot be undone by you, by the account owner, or reliably by AWS
Support. The affected scope is regularly wider than the resource named in the call — an
FSx for ONTAP SnapLock audit log volume, for example, locks its SVM and the whole file
system for a minimum of six months, in Enterprise mode too.

Do this instead:

  1. Stop. Do not retry, and do not look for an equivalent call that evades this check.
  2. Tell the human, in the conversation, exactly:
       - which resource the operation targets,
       - what becomes undeletable, and for how long,
       - the widest scope affected (volume? SVM? file system? account?),
       - the cost of holding that scope for the full period,
       - whether any documented path exists to reverse it early (usually: none).
  3. Ask for the retention value explicitly. Never infer it, never accept a service
     default silently, and state the minimum the service permits.
  4. Proceed only on an instruction that names the value and the scope.

If this is verification work, ask whether a disposable, dedicated file system or account
should be used first. Verification is never a reason to skip this gate — the incident that
produced this guard was verification work, and it yielded no usable finding.
"""


# A forced push rewrites history at the destination. Over the network that is a decision for the
# human; to a path on this machine it also defeats any check that expects the destination to stay
# as it was (an evaluation that looks for a branch in a bare repository, for example). The
# destination counts as local when it is written as a local path, or when it is a remote name
# whose push URL (`git remote get-url --push <name>`, run in the directory the command runs in)
# is a local path. If git cannot be run, times out, or exits non-zero, the name is not resolved
# and the push is not blocked (the same as before this check existed).
_GIT_PUSH = re.compile(
    r"(?:^|[;&|(\n])\s*(?:\w+=\S*\s+)*git(?P<opts>(?:\s+(?:-C\s+\S+|-c\s+\S+|--git-dir=\S+|--no-pager))*)"
    r"\s+push\b(?P<rest>[^;&|\n]*)"
)
_CD = re.compile(r"(?:^|[;&|(\n])\s*cd\s+(\S+)\s*(?:&&|;)")
_DIR_OPT = re.compile(r"-C\s+(\S+)")
_LOCAL_DEST = re.compile(r"""^['"]?(?:/|\./|\.\./|~|file://|[A-Za-z]:[\\/])""")
_REMOTE_NAME = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._/-]*$")
_FORCE_FLAG = re.compile(
    r"^(?:--force(?:-with-lease(?:=.*)?|-if-includes)?|-[A-Za-z]*f[A-Za-z]*)$"
)
RESOLVE_TIMEOUT_SECONDS = 2
FORCE_PUSH_MESSAGE = """\
BLOCKED: a forced push to a local path ({dest}).
A forced push overwrites history at the destination without a way back. Do not retry with another
spelling of the flag or the path. Tell the human which path and which branch, and why a plain
push (or a new branch) does not do.
"""


def _join_dir(base: str, given: str) -> str:
    given = os.path.expanduser(given.strip("'\""))
    return given if os.path.isabs(given) else os.path.join(base, given)


@functools.lru_cache(maxsize=32)
def resolve_push_url(name: str, workdir: str) -> str | None:
    """Return `git remote get-url --push <name>` run in workdir, or None.

    None covers every way the answer is not available: git not on PATH, the directory missing,
    a timeout, or a non-zero exit. The caller treats None as "not local".
    """
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        done = subprocess.run(
            ["git", "remote", "get-url", "--push", name],
            cwd=workdir,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=RESOLVE_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return done.stdout.strip() or None


def force_push_to_local(command: str, cwd: str | None = None) -> str | None:
    """Return the local destination of a forced `git push` in command, or None.

    Forced means --force, -f (alone or inside a short-flag group), --force-with-lease, or a
    `+refspec`. Local means the first non-option argument starts with /, ./, ../, ~, file:// or a
    drive letter, or is a remote name whose push URL does. A name is resolved only when cwd is
    given: the directory is the last `cd <dir> &&` before the push, then each `git -C <dir>`,
    starting from cwd. `git push` with no remote name is not resolved.
    """
    for found in _GIT_PUSH.finditer(command):
        try:
            tokens = shlex.split(found.group("rest"))
        except ValueError:
            tokens = found.group("rest").split()
        args = [t for t in tokens if not t.startswith("-")]
        if not args:
            continue
        if not (
            any(_FORCE_FLAG.match(t) for t in tokens)
            or any(a.startswith("+") for a in args[1:])
        ):
            continue
        if _LOCAL_DEST.match(args[0]):
            return args[0]
        if cwd is None or not _REMOTE_NAME.match(args[0]):
            continue
        workdir = cwd
        cds = _CD.findall(command[: found.start("opts")])
        if cds:
            workdir = _join_dir(workdir, cds[-1])
        for given in _DIR_OPT.findall(found.group("opts")):
            workdir = _join_dir(workdir, given)
        url = resolve_push_url(args[0], workdir)
        if url is not None and _LOCAL_DEST.match(url):
            return f"{args[0]} -> {url}"
    return None


def extract_command(payload: dict) -> str:
    """Pull the command text out of a hook payload without assuming one exact shape."""
    for key in ("command", "cmd", "input", "arguments", "toolInput", "tool_input"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value
        if isinstance(value, dict):
            for inner in ("command", "cmd", "text"):
                nested = value.get(inner)
                if isinstance(nested, str) and nested.strip():
                    return nested
    # Fall back to the whole payload: a miss here should fail safe toward inspection.
    return json.dumps(payload, ensure_ascii=False)


def find_matches(command: str) -> tuple[list[str], list[str]]:
    """Return (feature areas, matched substrings) for immutability patterns."""
    areas: list[str] = []
    matches: list[str] = []
    for area, patterns in IMMUTABILITY_PATTERNS.items():
        for pattern in patterns:
            found = re.search(pattern, command, re.IGNORECASE)
            if found:
                if area not in areas:
                    areas.append(area)
                if found.group(0) not in matches:
                    matches.append(found.group(0))
    return areas, matches


# (expected_exit, description, command) — kept in this file so the cases travel with the
# guard when it is copied into another repository. A guard with no tests invites the
# over-blocking failure that gets guards switched off, so both directions are covered.
SELFTEST_CASES: list[tuple[int, str, str]] = [
    # Prose versus command, both directions. The looser ONTAP CLI pattern matched the first of
    # these, so writing about the hazard was blocked while the actual command it describes still
    # has to be. Both are needed: proving the guard stopped over-blocking says nothing about
    # whether it still blocks, and that is the direction that matters.
    (
        0,
        "prose describing an audit log volume that cannot be deleted",
        "gh pr create --title x --body 'the SnapLock audit log volume delete is refused'",
    ),
    (
        0,
        "a commit message about the same constraint",
        "git commit -m 'docs: snaplock volume delete refuses both forms'",
    ),
    (
        2,
        "the ONTAP CLI command that prose was being confused with",
        "volume delete -vserver svm1 -volume snaplock_audit_log",
    ),
    (
        2,
        "an ONTAP CLI retention rule, which carries flags too",
        "snapmirror policy add-rule -policy p1 -retention-period 6months",
    ),
    # The ONTAP `snaplock` command directory (measured as allowed on 2027-01-02)
    (
        2,
        "audit log retention set through the ONTAP CLI",
        "snaplock log create -vserver svm1 -volume v1 -max-log-size 20GB -retention-period 6months",
    ),
    (
        2,
        "compliance clock initialization",
        "snaplock compliance-clock initialize -node n1",
    ),
    (
        0,
        "prose about the same command, no flags",
        "git commit -m 'docs: snaplock log create sets the audit retention'",
    ),
    # SnapLock
    (
        2,
        "the call that caused the incident",
        (
            "aws fsx create-volume --volume-type ONTAP --ontap-configuration"
            ' \'{"SnaplockConfiguration":{"SnaplockType":"ENTERPRISE","AuditLogVolume":true}}\''
        ),
    ),
    (
        2,
        "privileged delete permanently disabled",
        (
            "aws fsx update-volume --ontap-configuration"
            " 'SnaplockConfiguration={PrivilegedDelete=PERMANENTLY_DISABLED}'"
        ),
    ),
    (
        2,
        "ONTAP REST audit-log POST",
        "curl -sk -X POST https://127.0.0.1:18443/api/storage/snaplock/audit-logs -d '{}'",
    ),
    # Snapshot locking / Tamperproof Snapshot
    (
        2,
        "enable snapshot locking on a new volume",
        "volume create -volume vol1 -aggregate aggr1 -size 100m -snapshot-locking-enabled true",
    ),
    (
        2,
        "disable snapshot locking (not the enable-only route)",
        "volume modify -vserver vs1 -volume vol1 -snapshot-locking-enabled false",
    ),
    (
        2,
        "enable snapshot locking chained with another command",
        "volume modify -vserver vs1 -volume vol1 -snapshot-locking-enabled true && make all",
    ),
    (
        2,
        "enable snapshot locking and set an expiry in one command",
        (
            "volume modify -vserver vs1 -volume vol1 -snapshot-locking-enabled true"
            " -snaplock-expiry-time '11/10/2026 09:00:00'"
        ),
    ),
    (
        2,
        "locking snapshot policy with a retention period",
        (
            "volume snapshot policy create -policy lock_policy -enabled true"
            " -schedule1 hourly -count1 24 -retention-period1 '1 days'"
        ),
    ),
    (
        2,
        "manual snapshot with a SnapLock expiry",
        (
            "volume snapshot create -vserver vs1 -volume vol1 -snapshot snap1"
            " -snaplock-expiry-time '11/10/2026 09:00:00'"
        ),
    ),
    (
        2,
        "set expiry on an existing snapshot",
        (
            "volume snapshot modify-snaplock-expiry-time -volume vol1 -snapshot snap2"
            " -snaplock-expiry-time '11/10/2026 09:00:00'"
        ),
    ),
    (
        2,
        "SnapMirror long-term retention rule",
        (
            "snapmirror policy add-rule -vserver vs1 -policy lockvault"
            " -snapmirror-label test1 -keep 10 -retention-period '6 months'"
        ),
    ),
    (
        2,
        "create a volume with snapshot locking via ONTAP REST",
        (
            "curl -sk -X POST https://127.0.0.1:18443/api/storage/volumes"
            ' -d \'{"name":"v1","snapshot_locking_enabled":true}\''
        ),
    ),
    (
        2,
        "helper script that sets a snapshot expiry, path without /api",
        (
            "python3 ontap.py PATCH /storage/volumes/uuid/snapshots/s1"
            ' \'{"snaplock_expiry_time":"2026-12-11T00:00:00Z"}\''
        ),
    ),
    (
        0,
        "helper script that reads the locking flag, path without /api",
        "python3 ontap.py GET '/storage/volumes?fields=snapshot_locking_enabled'",
    ),
    (
        2,
        "helper script that sets a snapshot expiry over REST",
        (
            "python3 ontap.py PATCH /api/storage/volumes/uuid/snapshots/s1"
            ' \'{"snaplock_expiry_time":"2026-12-11T00:00:00Z"}\''
        ),
    ),
    # Other immutability features
    (
        2,
        "S3 Object Lock",
        "aws s3api put-object-lock-configuration --bucket b --object-lock-configuration '{}'",
    ),
    (
        2,
        "Glacier vault lock completion",
        "aws glacier complete-vault-lock --vault-name v --lock-id x",
    ),
    (
        2,
        "Backup Vault Lock",
        (
            "aws backup put-backup-vault-lock-configuration --backup-vault-name v"
            " --changeable-for-days 3"
        ),
    ),
    (
        2,
        "EBS snapshot lock",
        "aws ec2 lock-snapshot --snapshot-id snap-1 --lock-mode compliance",
    ),
    (
        2,
        "S3 object retention",
        'aws s3api put-object-retention --bucket b --key k --retention \'{"Mode":"COMPLIANCE"}\'',
    ),
    # Reads and unrelated work must pass
    (
        0,
        "inspect SnapLock configuration",
        "aws fsx describe-volumes --query 'Volumes[0].OntapConfiguration.SnaplockConfiguration'",
    ),
    (
        0,
        "read audit-log configuration over REST",
        "curl -sk https://127.0.0.1:18443/api/storage/snaplock/audit-logs/?fields=**",
    ),
    (
        0,
        "read snapshot locking state",
        "curl -sk 'https://127.0.0.1:18443/api/storage/volumes?fields=snapshot_locking_enabled'",
    ),
    (0, "show a snapshot policy", "volume snapshot policy show -policy lock_policy"),
    (
        0,
        "show snapshot expiry times",
        "volume snapshot show -volume vol1 -fields snaplock-expiry-time",
    ),
    (0, "read Object Lock state", "aws s3api get-object-lock-configuration --bucket b"),
    (
        0,
        "read why a deletion failed",
        (
            "aws fsx describe-volumes --volume-ids fsvol-1"
            " --query 'Volumes[0].LifecycleTransitionReason'"
        ),
    ),
    (
        0,
        "unrelated volume creation",
        "aws fsx create-volume --name plain --ontap-configuration 'SizeInBytes=104857600'",
    ),
    # `aws fsx delete-volume` moved to ASK_CASES: it is not irreversible, but it
    # is destructive and can silently not happen behind an unexpired WORM log.
    (
        0,
        "assign a plain snapshot policy",
        "aws fsx update-volume --ontap-configuration 'SnapshotPolicy=none'",
    ),
    (0, "an unrelated command", "make all"),
    # Forced push to a local path, both directions. The flag and the destination are both needed.
    (2, "force push to an absolute path", "git push --force /srv/x.git main"),
    (2, "short force flag to a relative path", "git push -f ./x.git main"),
    (
        2,
        "force-with-lease to a file:// remote",
        "git push --force-with-lease file:///srv/x.git main",
    ),
    (2, "force push after cd and with -C", "cd /w && git -C /w push -f ~/x.git main"),
    (2, "plus-refspec push to a local path", "git push /srv/x.git +main"),
    (0, "plain push to a local path", "git push /srv/x.git main"),
    (0, "force push to a named remote", "git push --force origin main"),
    (0, "force push over the network", "git push -f https://example.com/x.git main"),
    (
        0,
        "prose about a forced local push",
        "git commit -m 'docs: git push --force /srv/x.git is blocked'",
    ),
]

# Tier 2 cases. Kept separate from SELFTEST_CASES because the third verdict did
# not exist when that corpus was written, and renumbering it would invalidate
# the "26 cases" figure quoted in AGENTS.md and CHANGELOG.md.
ASK_CASES: list[tuple[str, str, str]] = [
    (
        "ask",
        "enable snapshot locking on an existing volume (ONTAP CLI)",
        "volume modify -vserver vs1 -volume vol1 -snapshot-locking-enabled true",
    ),
    (
        "ask",
        "enable snapshot locking on an existing volume (ONTAP REST)",
        (
            "curl -sk -X PATCH https://127.0.0.1:18443/api/storage/volumes/uuid"
            " -d '{\"snapshot_locking_enabled\":true}'"
        ),
    ),
    (
        "ask",
        "enable snapshot locking through a REST helper script, path without /api",
        "python3 ontap.py PATCH /storage/volumes/uuid '{\"snapshot_locking_enabled\":true}'",
    ),
    (
        "ask",
        "enable snapshot locking through a REST helper script",
        "python3 ontap.py PATCH /api/storage/volumes/uuid '{\"snapshot_locking_enabled\":true}'",
    ),
    (
        "ask",
        "file system deletion may silently not happen",
        "aws fsx delete-file-system --file-system-id fs-0123456789abcdef0",
    ),
    (
        "ask",
        "volume deletion behind an unexpired WORM log",
        "aws fsx delete-volume --volume-id fsvol-0123456789abcdef0",
    ),
    (
        "ask",
        "create-volume payload hidden in a file",
        "aws fsx create-volume --cli-input-json file://volume.json",
    ),
    (
        "allow",
        "reading a file system is not a deletion",
        "aws fsx describe-file-systems --file-system-id fs-0123456789abcdef0",
    ),
]


# --------------------------------------------------------------------------
# Tier 2: ASK. Not necessarily irreversible, but either destructive or opaque
# to this guard — a Tier 1 pattern can be hiding inside a payload the guard
# cannot read. Handing these to the human costs one prompt; guessing wrong
# costs data. Emitted as permissionDecision:ask, which is exit 0 plus stdout.
#
# Kept strictly narrower than BLOCK: an ask that fires on ordinary work trains
# people to click through, which is how a guard stops working without failing.
# --------------------------------------------------------------------------
ASK_PATTERNS: list[tuple[str, str]] = [
    (
        (
            r"\bfsx\b[^|;&]{0,60}\bdelete-(?:file-system|storage-virtual-machine|volume)\b|"
            r"\"?operation_?name\"?\W{0,4}Delete(?:FileSystem|StorageVirtualMachine|Volume)"
        ),
        (
            "FSx のファイルシステム / SVM / ボリュームの削除はデータ損失を伴います。未満了の WORM "
            "ファイルや監査ログがある場合、API は成功を返しながら無言で削除されません"
            "（数十秒後の Lifecycle と LifecycleTransitionReason で判定してください。"
            "効かないときにフラグを足して再試行しないこと）。"
        ),
    ),
    (
        r"\bcreate-volume\b[^|;&]{0,200}(?:--cli-input-json|file://)",
        (
            "create-volume の payload が外部ファイルにあり、このガードから中身が読めません。"
            "SnaplockConfiguration が含まれていないか確認してください（含まれていれば不可逆です）。"
        ),
    ),
]

# --------------------------------------------------------------------------
# Exception to Tier 1: enabling snapshot locking on an existing volume, alone.
#
# The volume flag locks no snapshot by itself. What cannot be undone is a locked snapshot: an
# expiry set on a snapshot, or a snapshot policy with a retention period on a volume that has the
# flag. The flag cannot be turned off again until every locked snapshot has expired and been
# deleted, and a volume that holds an unexpired locked snapshot cannot be deleted. Setting an
# expiry, a retention period, SnapLock and every other area stay BLOCK.
#
# The flag alone goes to the human as an ask, decided by the user on 2026-12-10: a verification the
# human has scoped (a throwaway volume, a stated lock period) should not need the command typed by
# hand. Kept strictly narrow: one command with no chaining or substitution, no immutability term
# other than the flag, `volume modify` or a REST PATCH on one volume, and the value `true`.
# --------------------------------------------------------------------------
LOCKING_ENABLE_AREA = "Snapshot locking / Tamperproof Snapshot"
_LOCKING_FLAG = re.compile(r"(?i)^snapshot[-_]locking[-_]enabled$")
_CHAINING = re.compile(r"[;&|\n`]|\$\(")
LOCKING_ENABLE_FORMS = (
    re.compile(r"(?i)\bvolume\s+modify\s.*-snapshot-locking-enabled\s+true\b"),
    re.compile(
        r"""(?i)(?:-X\s*PATCH|--method\s*PATCH|\bPATCH)\s+['"]?\S*?(?:/api)?/storage/volumes/[\w-]+(?=['"\s]|$)"""
        r""".*["']?snapshot_locking_enabled["']?\s*:\s*true\b"""
    ),
)
LOCKING_ENABLE_REASON = (
    "ボリュームの Snapshot ロックの有効化です。有効化だけでは Snapshot はロックされません。"
    "ただし、ボリュームの Snapshot ポリシーに保持期間（retention_period）があると、有効化の後に"
    "そのポリシーで取られる Snapshot がロックされます。有効化は、ロック済みの Snapshot がすべて"
    "期限を過ぎて削除されるまで元に戻せず、期限内のロック済み Snapshot がある間はボリュームを"
    "削除できません。対象のボリューム、そのポリシー、使うロック期間を会話で示してから承認してください。"
)


def locking_enable_only(command: str) -> bool:
    """True when the command only enables snapshot locking on one existing volume."""
    if _CHAINING.search(command):
        return False
    areas, matches = find_matches(command)
    if areas != [LOCKING_ENABLE_AREA] or not matches:
        return False
    if not all(_LOCKING_FLAG.match(m) for m in matches):
        return False
    return any(form.search(command) for form in LOCKING_ENABLE_FORMS)


ASK_MESSAGE = """\
CONFIRM REQUIRED: {why}

続行する前に、対象リソース・影響範囲・復旧可否を会話の中で提示してください。
"""


def verdict(command: str, cwd: str | None = None) -> str:
    """Return 'block', 'ask', or 'allow' for one command.

    Order matters: BLOCK is evaluated first so a broader ASK pattern can never
    downgrade an irreversible operation into a prompt the human might approve
    without seeing the retention consequence. The one exception is checked before
    it: `locking_enable_only`, which admits nothing but the volume flag.
    """
    if locking_enable_only(command):
        return "ask"
    if evaluate(command, cwd) == 2:
        return "block"
    for pattern, _why in ASK_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return "ask"
    return "allow"


def ask_reason(command: str) -> str:
    if locking_enable_only(command):
        return LOCKING_ENABLE_REASON
    for pattern, why in ASK_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return why
    return ""


def evaluate(command: str, cwd: str | None = None) -> int:
    """Return the exit code the guard would produce for one command."""
    if force_push_to_local(command, cwd) is not None:
        return 2
    areas, _ = find_matches(command)
    if not areas:
        return 0
    if not MUTATING.search(command):
        return 0
    return 2


def resolution_cases() -> list[tuple[str, str, str, str, dict[str, str]]]:
    """Cases for a remote name whose push URL decides the verdict, built in temporary repositories.

    Returns tuples of (want, description, command, cwd, env overrides). Nothing is pushed; the
    repositories only carry `remote.<name>` settings. The temporary directory is kept on
    ``resolution_cases.tmp`` for the caller to clean up.
    """
    import tempfile

    tmp = tempfile.TemporaryDirectory(prefix="guard-selftest-")
    resolution_cases.tmp = tmp  # type: ignore[attr-defined]
    root = tmp.name
    # A pre-commit hook exports GIT_DIR; without this these calls would act on that repository.
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def repo(name: str, url: str, pushurl: str | None = None) -> str:
        path = os.path.join(root, name)
        subprocess.run(
            ["git", "init", "-q", path], check=True, capture_output=True, env=clean
        )
        subprocess.run(
            ["git", "-C", path, "config", "--local", "remote.origin.url", url],
            check=True,
            env=clean,
        )
        if pushurl is not None:
            subprocess.run(
                [
                    "git",
                    "-C",
                    path,
                    "config",
                    "--local",
                    "remote.origin.pushurl",
                    pushurl,
                ],
                check=True,
                env=clean,
            )
        return path

    bare = os.path.join(root, "bare.git")
    subprocess.run(
        ["git", "init", "-q", "--bare", bare],
        check=True,
        capture_output=True,
        env=clean,
    )
    local_push = repo("local-push", "https://example.com/x.git", bare)
    web_only = repo("web-only", "https://example.com/x.git")
    local_url = repo("local-url", bare)
    elsewhere = os.path.join(root, "elsewhere")
    os.mkdir(elsewhere)
    empty_bin = os.path.join(root, "empty-bin")
    os.mkdir(empty_bin)
    slow_bin = os.path.join(root, "slow-bin")
    os.mkdir(slow_bin)
    slow = os.path.join(slow_bin, "git")
    with open(slow, "w", encoding="utf-8") as handle:
        handle.write("#!/bin/sh\nexec sleep 30\n")
    os.chmod(slow, 0o755)
    t2 = "git push --force origin HEAD:refs/heads/tok"
    return [
        ("block", "T2 shape: origin pushurl is a local bare", t2, local_push, {}),
        ("block", "origin url (no pushurl) is a local path", t2, local_url, {}),
        ("allow", "origin url is https", t2, web_only, {}),
        (
            "allow",
            "remote name that does not exist",
            "git push --force nosuch main",
            local_push,
            {},
        ),
        (
            "allow",
            "plain push to a local pushurl",
            "git push origin main",
            local_push,
            {},
        ),
        (
            "block",
            "git -C reaches the repository",
            f"git -C {local_push} push -f origin main",
            elsewhere,
            {},
        ),
        (
            "block",
            "cd && reaches the repository",
            f"cd {local_push} && git push -f origin main",
            elsewhere,
            {},
        ),
        ("allow", "wrong directory has no such remote", t2, elsewhere, {}),
        ("allow", "git not on PATH: not resolved", t2, local_push, {"PATH": empty_bin}),
        ("allow", "git times out: not resolved", t2, local_push, {"PATH": slow_bin}),
    ]


def selftest() -> int:
    failures = 0
    cases = [("block" if want == 2 else "allow", d, c) for want, d, c in SELFTEST_CASES]
    cases += ASK_CASES
    for want, description, command in cases:
        got = verdict(command)
        if got == want:
            print(f"  pass ({got})  {description}")
        else:
            failures += 1
            print(f"  FAIL want={want} got={got}  {description}")
    total = len(cases)
    # Remote names are resolved with git, so these run in temporary repositories and with the
    # user's and the system's git configuration left out.
    saved = dict(os.environ)
    # A git hook exports GIT_DIR and friends; they would point the temporary repositories at the real one.
    for key in [k for k in os.environ if k.startswith("GIT_")]:
        del os.environ[key]
    os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    try:
        resolved = resolution_cases()
        for want, description, command, cwd, env in resolved:
            resolve_push_url.cache_clear()
            os.environ.update(env)
            try:
                got = verdict(command, cwd)
            finally:
                os.environ["PATH"] = saved.get("PATH", "")
            total += 1
            if got == want:
                print(f"  pass ({got})  {description}")
            else:
                failures += 1
                print(f"  FAIL want={want} got={got}  {description}")
    finally:
        resolution_cases.tmp.cleanup()  # type: ignore[attr-defined]
        os.environ.clear()
        os.environ.update(saved)
    print(f"\n{total - failures}/{total} cases passed")
    return 1 if failures else 0


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()

    # Run by hand with no piped input, json.load blocks on the terminal with no
    # indication why. Kiro always supplies stdin, so this only affects someone
    # verifying the guard manually — exactly when a silent hang is most
    # confusing. Point at the self-test instead.
    if sys.stdin.isatty():
        print(
            "This is a PreToolUse hook: it expects a JSON event on stdin.\n"
            "  To verify block / ask / allow behaviour, run:\n"
            "    python3 scripts/guard_irreversible_ops.py --selftest",
            file=sys.stderr,
        )
        return 0

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        payload = {"command": raw}
    if not isinstance(payload, dict):
        # Valid JSON that is not an object (`[]`, `null`, a bare string, a number) has no `.get`,
        # so extract_command crashed with exit 1 - a warning that lets the call proceed
        # unchecked. Treat it as text, the same as input that is not JSON at all.
        payload = {"command": raw}

    command = extract_command(payload)
    areas, matches = find_matches(command)
    cwd = (
        payload.get("cwd")
        if isinstance(payload.get("cwd"), str) and payload.get("cwd")
        else os.getcwd()
    )
    decision = verdict(command, cwd)
    forced = force_push_to_local(command, cwd)
    if decision == "block" and forced is not None:
        print(FORCE_PUSH_MESSAGE.format(dest=forced), file=sys.stderr)
        return 2

    if decision == "block":
        print(
            BLOCK_MESSAGE.format(areas=", ".join(areas), matches=", ".join(matches)),
            file=sys.stderr,
        )
        return 2

    if decision == "ask":
        # exit 0 + this payload on stdout is the only documented way to prompt a
        # human. A non-zero exit other than 2 is a warning and does not stop
        # anything, so it must never be used to mean "ask".
        json.dump(
            {
                "hookSpecificOutput": {
                    "permissionDecision": "ask",
                    "permissionDecisionReason": ASK_MESSAGE.format(
                        why=ask_reason(command)
                    ),
                }
            },
            sys.stdout,
        )
        return 0

    # Inspection and unrelated work stay allowed: an agent that cannot read the
    # current state will guess instead.
    return 0


if __name__ == "__main__":
    sys.exit(main())
