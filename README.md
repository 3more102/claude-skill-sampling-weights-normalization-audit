# Claude Code: sampling weights normalization audit

Offline membership and exact arithmetic audit for explicitly declared disjoint sample groups with assigned nonnegative decimal weights and a target total. No normalization, imputation or probabilistic inference.

```sh
git clone https://github.com/3more102/claude-skill-sampling-weights-normalization-audit.git
cd claude-skill-sampling-weights-normalization-audit
python3 -m unittest discover -s tests -v
python3 .claude/skills/sampling-weights-normalization-audit/scripts/audit.py examples/pass.json
```

Start Claude Code in this checkout and invoke `/sampling-weights-normalization-audit examples/pass.json`. To install into another trusted project, run from this checkout after replacing the destination:

```sh
dest=/path/to/project/.claude/skills/sampling-weights-normalization-audit
mkdir -p "$(dirname "$dest")" &&
if mkdir "$dest"; then
  cp -R .claude/skills/sampling-weights-normalization-audit/. "$dest/"
else
  echo "Refusing to overwrite an existing skill" >&2
fi
```

Python 3.9+ on POSIX with nofollow/nonblock support; only standard library. See [input contract](.claude/skills/sampling-weights-normalization-audit/references/contract.md) for explicit data and result limits. Synthetic examples and actual CLI tests included. No actual Claude Code runtime invocation was tested; see [official skill documentation](https://code.claude.com/docs/en/skills). This does not validate statistical sampling or clinical interpretations.

No license grant or third-party code included.
