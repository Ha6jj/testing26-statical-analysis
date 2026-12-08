# Домашнее задание 6

## Локальный запуск

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python scripts/run_static_analysis.py
```

Скрипт последовательно запускает black, flake8, flake8-cognitive-complexity,
pyrefly, vulture, bandit и pytest. Итоговый отчёт сохраняется в
`reports/static-analysis-report.md` и `reports/static-analysis-report.json`.

Только тесты:

```bash
python -m pytest -q
```

## CI

Workflow `static-analysis` запускается на `push` и `pull_request`, выполняет
все проверки по порядку и загружает `static-analysis-report` как artifact.
