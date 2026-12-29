# yandex-market-api — Claude/Agent Skill для Yandex Market Partner API

Skill-репозиторий: полный официальный OpenAPI 3.0 спек партнёрского API Яндекс
Маркета (167 путей / 177 операций на 29.12.2026) + CLI для навигации по нему.

- [SKILL.md](SKILL.md) — точка входа для агента: авторизация, businessId vs campaignId,
  модели размещения, грабли.
- [references/yandex-market-openapi.json](references/yandex-market-openapi.json) — спек,
  собранный из ветки `main` официального репо
  `github.com/yandex-market/yandex-market-partner-api`,
  обогащённый `x-ym-section` (функциональный тег + модели размещения).
- [references/index.md](references/index.md) — плоский индекс всех эндпоинтов по разделам.
- [scripts/lookup_endpoint.py](scripts/lookup_endpoint.py) — `tags` / `search` / `show` по спеку.

## Обновление спека

Снимок собран из [официальной ревизии `f177e3ce6c`](https://github.com/yandex-market/yandex-market-partner-api/tree/f177e3ce6cc4b8b31736ad973937b1fb6ded908e/openapi). Для повторной сборки из корня навыка нужны Node.js, Python 3 и доступ к GitHub:

```bash
revision=f177e3ce6cc4b8b31736ad973937b1fb6ded908e
dir=$(mktemp -d)
curl -fLsS "https://codeload.github.com/yandex-market/yandex-market-partner-api/tar.gz/$revision" -o "$dir/source.tar.gz" &&
tar -xzf "$dir/source.tar.gz" -C "$dir" &&
npx --yes @redocly/cli@2.99.0 bundle "$dir/yandex-market-partner-api-$revision/openapi/openapi.yaml" -o "$dir/bundled.json" &&
python3 scripts/build_spec.py --bundled "$dir/bundled.json" --revision "$revision"
```

Для обновления замени `revision` на полный SHA ветки `main` источника. Последняя команда работает без сети, добавляет `x-ym-section`, записывает ревизию в `x-source` и пересобирает индекс. Сверь изменения путей, моделей, `deprecated` и примеров в `SKILL.md`; проверь `python3 scripts/lookup_endpoint.py tags`.
