## Summary / Изменение

Describe what changed and why. / Опишите изменение и его цель.

## Checklist / Проверка

- [ ] `python -B -m unittest discover -s tests/unit` passes.
- [ ] `git diff --check` is clean.
- [ ] New `[[t:...]]` strings have Russian translations in `src/ru_ui.py` (no `'`, `"`, `\`, `<`, `>`, newlines).
- [ ] No external CDN links, inline `style="..."` in `index.html`, secrets, local databases, or proprietary RDL data.
- [ ] Impact on existing revisions, exchange schemas, and rollback is noted.

## Notes / Документация

Link relevant docs or test evidence if applicable. / Ссылка на документацию или результаты проверки, если применимо.
