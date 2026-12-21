# EDWall-Standard · Инвентаризация связей и контракт проекции графа

Карточка ST-02, редакция 1.3. Документ фиксирует фактическую инвентаризацию связей модели Soma 9fa9e3b, контракт `soma.graph/1` и эталонную реализацию проекции. Полная серверная поверхность и её подключение к интерфейсу и обмену выполняются в ST-03 и ST-04 на этом контракте. Код: [src/model/graph.py](../src/model/graph.py), схема: [schemas/graph/1.0.0/schema.json](../schemas/graph/1.0.0/schema.json), фикстуры: [tests/fixtures/release13/graph_project.json](../tests/fixtures/release13/graph_project.json), [tests/fixtures/release13/graph_expected.json](../tests/fixtures/release13/graph_expected.json), проверки: [tests/unit/test_graph.py](../tests/unit/test_graph.py).

## 1. Инвентаризация связей

Инвентаризация охватывает `ClassCatalog` (классы, наследование, установки), `Standard` (атрибуты, матрица требований, документы, маски, шаблоны, профили, слои, замены) и `definitions` (справочники, единицы, таксономии, расширения, сопоставления). Каждый обнаруженный тип либо имеет проекцию и тест, либо явное решение с причиной. Источник истины для списка — `RELATIONS` в модуле.

| Тип | Категория | Хранилище | Роль → обратная | Кардинальность out/in | Решение |
|---|---|---|---|---|---|
| `class_parent` | `class_inheritance` | `catalog.parents` | Parent → Subclass | one/many | проекция |
| `installation` | `functional_physical_document` | `catalog.installations` | Installed on → Functional position | many/many | проекция; пара tag/equipment, черновик редактируется |
| `document_requirement` | `functional_physical_document` | `model.documents` | Requires document → Required for | many/many | проекция; наследование при `basis.propagate` |
| `association_target` | `types_cardinality` | `definitions property.relation/targets` | тип ассоциации → Referenced by | many/many | проекция; роль берётся из поля `relation` |
| `taxonomy_membership` | `taxonomy` | `definitions membership` | Class → Taxonomies | many/many | проекция напрямую от узла таксономии к классу |
| `taxonomy_node_parent` | `taxonomy` | `definitions node.Parent` | Parent → Child node | one/many | проекция |
| `taxonomy_default` | `taxonomy` | `definitions default` | Default for → Defaults from | many/many | проекция; значение хранится в `value` |
| `property_assignment` | `properties_assignments` | `definitions property` | Permissible attribute → Classes | many/many | проекция |
| `requirement` | `properties_assignments` | `model.requirements` | Requirement → Required by class | many/many | проекция; прямые и наследуемые при `basis.propagate` |
| `tag_binding` | `properties_assignments` | `model.bindings` | Tag attribute → Tagged classes | many/many | проекция; `value` = enabled/disabled |
| `discipline_assignment` | `properties_assignments` | `model.assignments.discipline` | Discipline → Attributes | many/many | проекция; `stage` сохраняется |
| `source_assignment` | `properties_assignments` | `model.assignments.source` | Data source → Attributes | many/many | проекция; `stage` сохраняется |
| `attribute_measure` | `dictionaries_units` | `definitions attribute/property.measure` | Quantity → Attributes | one/many | проекция |
| `attribute_unit` | `dictionaries_units` | `definitions attribute/property.unit` | Unit → Attributes | many/many | проекция стабильной ссылки `unit/...` |
| `attribute_unit_symbol` | `dictionaries_units` | `model.attributes.unit` | Legacy unit symbol → Legacy attributes | many/many | проекция до миграции ST-03; узел `unit_symbol` помечен `legacy` |
| `measure_unit` | `dictionaries_units` | `definitions allowed` | Allowed unit → Quantity | many/many | проекция |
| `attribute_dictionary` | `dictionaries_units` | `definitions attribute/property.enumeration` | Dictionary → Attributes | many/many | проекция |
| `dictionary_item` | `dictionaries_units` | `definitions item.Parent` | Parent dictionary → Dictionary items | many/many | проекция |
| `mask_assignment` | `tag_document_templates` | `model.nominations` | Mask → Assigned classes | many/many | проекция; прямые и ближайшие наследуемые (`inherited=true`) |
| `rule_block` | `tag_document_templates` | `model.rules order` | Block → Mask occurrences | many/many | проекция; `position` различает повторные вхождения |
| `block_attribute` | `tag_document_templates` | `model.blocks` | Attribute → Blocks | many/many | проекция |
| `naming_assignment` | `tag_document_templates` | `definitions naming` | Naming template → Classes | many/many | проекция; прямые и ближайшие наследуемые |
| `template_part` | `tag_document_templates` | `definitions occurrence.Template` | Occurrence → Template | many/many | проекция; `position` из SortOrder |
| `part_element` | `tag_document_templates` | `definitions occurrence.Element` | Element → Occurrences | many/many | проекция |
| `schema_namespace` | `groups_rules` | `definitions schema.Namespace` | Namespace → Schemas | many/one | проекция |
| `schema_layout` | `groups_rules` | `definitions layout.Schema` | Layout → Schema | many/one | проекция |
| `layout_field` | `groups_rules` | `definitions field.Layout` | Field → Layout | many/one | проекция |
| `instance_schema` | `groups_rules` | `definitions instance.Schema` | Schema → Instances | many/many | проекция |
| `instance_target` | `groups_rules` | `definitions instance.Target` | Target class → Instances | many/one | проекция |
| `configuration_target` | `groups_rules` | `definitions formdata.Target` | Configured class → Configurations | many/one | проекция |
| `configuration_instance` | `groups_rules` | `definitions formdata.Instance` | Instance → Configuration | many/one | проекция |
| `definition_mapping` | `code_mappings` | `definitions mapping` | Code → Mapping | many/many | проекция; внешний код в `value` |
| `profile_mapping` | `code_mappings` | `model.profiles mappings` | External name → Profile mappings | many/many | проекция; внешнее имя в `value` |
| `class_origin` | `external_sources` | `catalog.classes origin` | Origin → Classes | many/many | проекция для внешних источников; `PROJECT/DRAFT` остаётся в полях узла |
| `attribute_copy` | `external_sources` | `model.basis.copies` | Copied from → Copied attributes | many/many | проекция |
| `version_revision` | `versions_compositions` | ревизия проекта | Revision → Project | one/many | проекция; корневой узел ревизии |
| `project_base` | `versions_compositions` | `model.basis` | Base → Project | many/one | проекция |
| `attribute_layer` | `versions_compositions` | `model.layers` | Layer → Attributes | many/many | проекция; уровень и основание в `layer`/`value` |
| `attribute_successor` | `versions_compositions` | `model.successors` | Replacement → Replaced by | one/one | проекция |
| `aspect_code` | `groups_rules` | `definitions.*.GroupId` и аспекты | Aspect code → Owner | — | не ребро: хранится код справочника, а не стабильный ключ; показывается метаданными узла |
| `diagnostic_issue` | `properties_assignments` | `model/diagnostics.py` | Finding → Subject | — | вычисляется по запросу, не идентичность модели |
| `rule_history` | `versions_compositions` | `model.rule_history` | Snapshot → Rule | — | история для сравнения, не текущие рёбра |
| `server_event` | `versions_compositions` | `adapters/projects.py` | Change → Project | — | журнал изменений; ревизия представлена отдельным узлом |
| `library_link` | `external_sources` | `adapters/library.py link` | Library reference → Referenced by | — | сырые связи библиотеки CFIHOS остаются в браузере библиотеки; импортированные ссылки проецируются своими типами |
| `policy_entry` | `groups_rules` | `definitions policy` | Policy → Project | — | настройки валидации, не связь модели |
| `composition_metadata` | `versions_compositions` | `definitions composition/abstract` | Composition → Member | — | метаданные сборки выражены узлом ревизии и слоями |
| `grant_permission` | `properties_assignments` | `access.sqlite` | Permission → Subject | — | права доступа вне содержимого модели |
| `ui_favourite` | `properties_assignments` | `server/favourites` | Favourite → User | — | личное состояние интерфейса |

Обязательные категории STD-01 покрыты: наследование классов, таксономии и множественное членство, функциональные/физические/документные связи, типы и кратности, свойства и назначения, справочники и единицы, шаблоны тегов и документов, группы и правила, соответствия кодов, внешние источники, версии и композиции. Проверка полноты и решений — `test_relation_inventory_categories_and_decisions`.

## 2. Контракт проекции

`project(model, catalog, project=..., revision=..., checksum=..., state=...)` возвращает детерминированный словарь `soma.graph/1`:

- `contract`, `revision` (`project`, `revision`, `checksum`, `state`);
- `nodes`: отсортированы по `id`; поля `id, kind, key, code, title, role, source, revision, status, layer`;
- `edges`: отсортированы по `id`; поля `id, type, category, from, to, direction, role, reverse_role, source, revision, inherited, direct, owner, cardinality, stage, position, layer, value`.

Идентификатор узла — `<kind>/<percent-encoded key>`. Идентификатор ребра строится из типа, сторон и различающих полей (`@stage`, `#position`, `~owner` для наследуемого ребра, `=value` для `definition_mapping`). Узел содержит роль, источник и редакцию. Ребро направлено, несёт роль и обратную роль, источник, редакцию, признак наследуемого/прямого ребра и владельца наследования, кардинальность сторон, а также `stage`/`position`/`layer`/`value`, если они применимы.

Свойства контракта:

- проекция читает модель и не изменяет её; байты данных при смене языка и фильтров не меняются;
- сортировка узлов и рёбер стабильна, повторный вызов даёт те же байты;
- наследуемые требования, документы, маски и шаблоны обозначаются `inherited=true`, `direct=false`, `owner=<класс-источник>`;
- повторное вхождение блока в маску даёт отдельные рёбра с разными `position`;
- множественное членство класса в разных таксономиях даёт отдельные рёбра от каждого узла таксономии;
- устаревшие записи (`Obsolete=true`) остаются узлами со статусом `retired`;
- отсутствующая цель ссылки не создаёт ребро, чтобы не подменять идентичность.

## 3. Запросы и большие модели

`neighbors(graph, root, depth=1, types=None, direction="both", limit=100, offset=0, edge_limit=500)`:

- обход в ширину с детерминированным порядком; `direction`: `both`, `out` (прямые), `in` (обратные);
- `types` — фильтр по типам связей; неизвестный тип — отказ `UNKNOWN_RELATION`;
- `limit`/`offset` — постраничная выдача узлов; `next_offset` задаёт следующую порцию;
- возвращаются рёбра выбранных типов, оба конца которых попали в страницу;
- `counts`: всего и показано узлов и рёбер; `truncated` и `reasons`: `node_limit`, `edge_limit`, `depth_limit`;
- `depth` от 1 до 8, отрицательные `limit`/`offset`, неизвестный корень дают коды `INVALID_DEPTH`, `INVALID_PAGE`, `NODE_NOT_FOUND`.

`find_path(graph, source, target, types=None, directed=True, max_depth=12)` возвращает кратчайший детерминированный путь `{nodes, edges, length}` или `None` в пределах ограничения. Обратный обход доступен через `directed=False` и `direction="in"`. Пример фикстуры: путь между узлами двух таксономий идёт через класс и обратное ребро членства.

## 4. Права и изменение связей

Чтение проекции не требует записи. Изменение связей выполняется через существующий доменный слой (`ClassWriter`, `registers.edit`, `validate_classes`) после проверки прав в `RelationEditor`:

- редактируют только роль `editor` в состоянии `draft` или `returned`; `reader`, `reviewer`, `editor` в `review`/`approved`/`published` получают `PERMISSION_DENIED`;
- `connect` проверяет роли tag/equipment, существование классов, уникальность пары и неизменность исходных связей;
- `set_parent` проверяет совпадение роли и запрещает цикл иерархии;
- `disconnect` удаляет только черновую проектную связь;
- `edit_register` применяет редактирование справочника и валидирует модель; отказ откатывает транзакцию.

Фикстуры прав и отказов: `permissions` и `refusals` в [graph_expected.json](../tests/fixtures/release13/graph_expected.json).

## 5. Версии и границы ST-03

Ревизия фиксируется в `revision` узла/ребра, корневых узлах `project/...` и `revision/...`, рёбрах версий и слоёв. Смена редакции R1→R2 меняет ревизию и статус, набор сущностей и типов связей сохраняется; смена языка интерфейса и повторный вызов дают идентичные байты. Контрольный SHA-256 канонической проекции R1 хранится в фикстуре.

ST-03 подключает `project`/`neighbors`/`find_path` к серверным операциям, заменяет клиентскую сборку `dependencies.js` на серверную проекцию, переводит легаси-строку `Attribute.unit` на стабильные ID единиц и добавляет типы связей в обменный пакет, если они нужны получателю.
