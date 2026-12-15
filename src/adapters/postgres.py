"""Transactional receiver for decoded SQL packages. PostgreSQL 17, Psycopg 3."""

from psycopg import sql
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row

from src.exchange.contract import TABLES, PackageError, columns, validate


def identifiers(fields):
    return sql.SQL(", ").join(map(sql.Identifier, fields))


def setup(db):
    """Create an empty receiver, once, as the database owner."""
    with db.transaction():
        db.execute("CREATE SCHEMA soma")
        db.execute("""
            CREATE TABLE soma.editions (
                package_id text PRIMARY KEY,
                project_id text NOT NULL,
                revision text NOT NULL,
                profile_version text NOT NULL,
                UNIQUE (project_id, revision, profile_version),
                UNIQUE (project_id, package_id)
            )
        """)
        db.execute("""
            CREATE TABLE soma.active (
                project_id text PRIMARY KEY,
                package_id text NOT NULL,
                FOREIGN KEY (project_id, package_id) REFERENCES soma.editions(project_id, package_id)
            )
        """)
        types = {"positive": "bigint", "count": "bigint", "boolean": "boolean", "decimal": "numeric"}
        for name, spec in TABLES.items():
            definitions = []
            for field, kind in columns(name).items():
                pg_type = types.get(kind.removesuffix("?"), "text")
                suffix = "" if kind.endswith("?") else " NOT NULL"
                definitions.append(sql.SQL("{} {}").format(
                    sql.Identifier(field), sql.SQL(pg_type + suffix)))
            definitions.append(sql.SQL("PRIMARY KEY (package_id, {})").format(
                identifiers(spec["primary"])))
            for key in spec.get("unique", []):
                definitions.append(sql.SQL("UNIQUE (package_id, {})").format(identifiers(key)))
            definitions.append(sql.SQL("FOREIGN KEY (package_id) REFERENCES soma.editions(package_id)"))
            db.execute(sql.SQL("CREATE TABLE soma.{} ({})").format(
                sql.Identifier(name), sql.SQL(", ").join(definitions)))

        # Forward and self references are checked after all tables have been loaded.
        for name, spec in TABLES.items():
            for field, ref in spec.get("refs", {}).items():
                table, column = ref.split(".")
                db.execute(sql.SQL("""
                    ALTER TABLE soma.{} ADD FOREIGN KEY (package_id, {})
                    REFERENCES soma.{} (package_id, {}) DEFERRABLE INITIALLY DEFERRED
                """).format(*map(sql.Identifier, (name, field, table, column))))


def read_package(db, package_id):
    """Small acceptance packages only. Restore exact decimal strings for the contract."""
    result = {}
    with db.cursor(row_factory=dict_row) as cur:
        for name in TABLES:
            fields = columns(name)
            expressions = [sql.SQL("{}::text AS {}").format(sql.Identifier(k), sql.Identifier(k))
                           if kind.rstrip("?") == "decimal" else sql.Identifier(k)
                           for k, kind in fields.items()]
            cur.execute(sql.SQL("SELECT {} FROM soma.{} WHERE package_id = %s").format(
                sql.SQL(", ").join(expressions), sql.Identifier(name)), (package_id,))
            result[name] = cur.fetchall()
    return result


def same_rows(first, second):
    for name, spec in TABLES.items():
        def ordered(rows):
            return sorted(rows, key=lambda row: tuple(row[k] for k in spec["primary"]))
        if ordered(first[name]) != ordered(second[name]):
            return False
    return True


def load(db, package):
    """Validate, stage, insert and activate atomically. Return False for an exact replay."""
    if not db.autocommit or db.info.transaction_status != TransactionStatus.IDLE:
        raise ValueError("Provide an idle autocommit connection for the pilot")
    validate(package)
    header = package["Manifest"][0]
    if header["profile"] != "SQL":
        raise PackageError("Manifest: SQL profile required")
    package_id = header["package_id"]
    with db.transaction(), db.cursor() as cur:
        cur.execute("SELECT 1 FROM soma.editions WHERE package_id = %s", (package_id,))
        if cur.fetchone():
            if not same_rows(read_package(db, package_id), package):
                raise PackageError("Manifest: existing package_id has different content")
            return False

        for name in TABLES:
            fields = columns(name)
            staging = sql.Identifier("stage_" + name)
            cur.execute(sql.SQL("CREATE TEMP TABLE {} (LIKE soma.{}) ON COMMIT DROP").format(
                staging, sql.Identifier(name)))
            statement = sql.SQL("COPY {} ({}) FROM STDIN").format(staging, identifiers(fields))
            with cur.copy(statement) as stream:
                for row in package[name]:
                    stream.write_row(tuple(row[k] for k in fields))

        cur.execute("INSERT INTO soma.editions (package_id, project_id, revision, profile_version) "
                    "VALUES (%s, %s, %s, %s)",
                    (package_id, header["project_id"], header["revision"], header["profile_version"]))
        for name in TABLES:
            cur.execute(sql.SQL("INSERT INTO soma.{} SELECT * FROM pg_temp.{}").format(
                sql.Identifier(name), sql.Identifier("stage_" + name)))
        stored = read_package(db, package_id)
        validate(stored)
        if not same_rows(stored, package):
            raise PackageError("SQL round trip changed the package")
        cur.execute("""
            INSERT INTO soma.active (project_id, package_id) VALUES (%s, %s)
            ON CONFLICT (project_id) DO UPDATE SET package_id = EXCLUDED.package_id
        """, (header["project_id"], package_id))
    return True


PUMP_QUERY = """
    SELECT s.name, r.state, u.symbol, r.layer_id, src.name, r.data_source,
           cr.expression, cr.dialect, cr.match_mode, cr.case_sensitive
    FROM soma.editions e
    JOIN soma."Classes" c ON c.package_id = e.package_id
    JOIN soma."Requirements" r ON r.package_id = c.package_id
        AND r.class_id = c.id AND r.role = c.role
    JOIN soma."Attributes" a ON a.package_id = r.package_id AND a.id = r.attribute_id
    JOIN soma."Stages" s ON s.package_id = r.package_id AND s.id = r.stage_id
    JOIN soma."Units" u ON u.package_id = r.package_id AND u.id = coalesce(r.unit_id, a.unit_id)
    JOIN soma."Layers" l ON l.package_id = r.package_id AND l.id = r.layer_id
    JOIN soma."Sources" src ON src.package_id = l.package_id AND src.id = l.source_id
    JOIN soma."ClassRules" cr ON cr.package_id = c.package_id
        AND cr.class_id = c.id AND cr.role = c.role
    WHERE e.project_id = %s AND e.revision = %s AND e.profile_version = %s
        AND c.id = %s AND c.role = %s AND s.id = %s AND a.id = %s AND r.discipline_id = %s
"""


# Return requested-stage properties alongside the delivery document, if any.
STANDARD_QUERY = """
    SELECT a.name, r.state, u.symbol, r.data_source, d.name, cr.expression,
           l.level, coalesce(r.minimum,a.minimum), coalesce(r.maximum,a.maximum)
    FROM soma.editions e
    JOIN soma."Classes" c ON c.package_id=e.package_id
    JOIN soma."Requirements" r ON r.package_id=c.package_id AND r.class_id=c.id AND r.role=c.role
    JOIN soma."Attributes" a ON a.package_id=r.package_id AND a.id=r.attribute_id
    JOIN soma."Stages" s ON s.package_id=r.package_id AND s.id=r.stage_id
    JOIN soma."Layers" l ON l.package_id=r.package_id AND l.id=r.layer_id
    LEFT JOIN soma."Units" u ON u.package_id=a.package_id AND u.id=coalesce(r.unit_id,a.unit_id)
    LEFT JOIN soma."ClassRules" cr ON cr.package_id=c.package_id AND cr.class_id=c.id
    LEFT JOIN (
        SELECT req.package_id, req.class_id, doc.name
        FROM soma."DocumentRequirements" req
        JOIN soma."Classes" doc ON doc.package_id=req.package_id AND doc.id=req.document_id
        JOIN soma."Stages" stage ON stage.package_id=req.package_id AND stage.id=req.stage_id
        WHERE stage.name='Поставка' AND req.state='required'
    ) d ON d.package_id=c.package_id AND d.class_id=c.id
    WHERE e.project_id=%s AND e.revision=%s AND c.role=%s AND c.code=%s AND s.name=%s
"""
