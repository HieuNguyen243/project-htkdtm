// Isolated PostgreSQL/WASM checks. Never opens a connection to Supabase.
// PYTHON must have the existing Python BI dependencies installed.
// PGLITE_MODULE points to @electric-sql/pglite/dist/index.js installed separately.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';

const here = dirname(fileURLToPath(import.meta.url));
const database = resolve(here, '..');
const python = process.env.PYTHON || 'python';
const moduleName = process.env.PGLITE_MODULE
  ? pathToFileURL(resolve(process.env.PGLITE_MODULE)).href
  : '@electric-sql/pglite';
const { PGlite } = await import(moduleName);
const fixture = JSON.parse(execFileSync(python, [resolve(here, 'build_superset_fixture.py')], {
  encoding: 'utf8', maxBuffer: 10 * 1024 * 1024,
}));
const db = new PGlite();
let checks = 0;
const check = (condition, message) => { assert.ok(condition, message); checks++; };
const one = async (sql, params = []) => (await db.query(sql, params)).rows[0];
const number = value => Number(value);
const near = (actual, expected, label) => check(actual !== null && Math.abs(number(actual) - expected) < 0.011, label);
const bundle = readFileSync(resolve(database, 'supabase/010_deploy_superset_views.sql'), 'utf8');
const datasets = ['vw_batch_market_price', 'vw_batch_affordability', 'vw_batch_listing_quality', 'vw_import_batch_quality'];

try {
  await db.exec('CREATE ROLE anon; CREATE ROLE authenticated;');
  await db.exec(readFileSync(resolve(database, 'supabase/001_create_schema.sql'), 'utf8'));
  for (const name of ['002_create_tables.sql', '003_constraints_indexes.sql', '005_extend_tv1_schema.sql']) {
    await db.exec(readFileSync(resolve(database, 'migrations', name), 'utf8'));
  }
  await db.exec(bundle);

  // Insert the actual validated snapshots into this memory-only database.
  for (const batch of fixture.batches) {
    const { catalog: c, manifest: m, rows } = batch;
    await db.query(`INSERT INTO audit.ingest_batch
      (batch_id,schema_version,dataset_version,export_mode,data_origin,checksum,
       import_status,total_rows,accepted_rows,batch_no,label)
      VALUES ($1,$2,$3,'full','real',$4,'succeeded',$5,$5,$6,$7)`,
      [c.id, m.schema_version, m.dataset_version, batch.checksum, rows.length, c.sequence, c.label]);
    for (const row of rows) {
      await db.query(`INSERT INTO core.listing (listing_id,source_name,source_record_key,first_seen_at)
        VALUES ($1,$2,$3,$4) ON CONFLICT (listing_id) DO UPDATE
        SET first_seen_at=LEAST(core.listing.first_seen_at, EXCLUDED.first_seen_at)`,
        [row.listing_id, row.source_name, row.source_record_key, row.collected_at]);
      const snapshot = { ...row, batch_id: c.id };
      delete snapshot.source_name;
      delete snapshot.source_record_key;
      const keys = Object.keys(snapshot);
      const values = keys.map(key => snapshot[key] !== null && typeof snapshot[key] === 'object'
        ? JSON.stringify(snapshot[key]) : snapshot[key]);
      await db.query(`INSERT INTO core.listing_snapshot (${keys.join(',')})
        VALUES (${keys.map((_, i) => '$' + (i + 1)).join(',')})`, values);
    }
  }

  for (const name of datasets) {
    check(number((await one(`SELECT COUNT(*) AS n FROM analytics.${name}`)).n) === 0,
      `${name} hides succeeded but unpublished batches`);
  }
  await db.exec("UPDATE audit.ingest_batch SET published_at=now();");
  await db.exec(bundle); // Reapplying must not remove data or fail on columns/indexes.
  check(number((await one('SELECT COUNT(*) AS n FROM core.listing_snapshot')).n) === 782, 'reapply preserves all 782 snapshots');
  check((await one('SELECT batch_id FROM analytics.vw_available_batches ORDER BY batch_no DESC LIMIT 1')).batch_id
    === 'batch_202612_02_real', 'latest is ordered by batch_no');

  const expected = [
    { id: 'batch_202611_01_real', n: 672, room: 650, median: 3800000, p25: 2800000,
      p75: 4800000, m2: 153333.33, m2n: 649, budget: [66,217,371,536], fee: 340, duplicate: 66, missingArea: 1 },
    { id: 'batch_202612_02_real', n: 110, room: 106, median: 3500000, p25: 2800000,
      p75: 4387500, m2: 143428.57, m2n: 106, budget: [13,42,72,92], fee: 67, duplicate: 10, missingArea: 0 },
  ];
  for (const e of expected) {
    const p = await one(`SELECT COUNT(DISTINCT listing_id) AS n, SUM(valid_price) AS valid,
      PERCENTILE_CONT(.5) WITHIN GROUP (ORDER BY rent_vnd_month) AS median,
      PERCENTILE_CONT(.25) WITHIN GROUP (ORDER BY rent_vnd_month) AS p25,
      PERCENTILE_CONT(.75) WITHIN GROUP (ORDER BY rent_vnd_month) AS p75,
      PERCENTILE_CONT(.5) WITHIN GROUP (ORDER BY rent_per_m2) AS m2,
      SUM(valid_rent_per_m2) AS m2n FROM analytics.vw_batch_market_price
      WHERE batch_id=$1 AND price_basis='room'`, [e.id]);
    check(number(p.n) === e.room && number(p.valid) === e.room, `${e.id} room sample`);
    for (const key of ['median', 'p25', 'p75', 'm2', 'm2n']) near(p[key], e[key], `${e.id} ${key}`);
    const a = await one(`SELECT SUM(affordable_2m) AS b2, SUM(affordable_3m) AS b3,
      SUM(affordable_4m) AS b4, SUM(affordable_5m) AS b5,
      1.0*SUM(affordable_3m)/NULLIF(SUM(valid_price),0) AS rate
      FROM analytics.vw_batch_affordability WHERE batch_id=$1 AND price_basis='room'`, [e.id]);
    check([a.b2,a.b3,a.b4,a.b5].every((v, i) => number(v) === e.budget[i]), `${e.id} all budget thresholds`);
    near(a.rate, e.budget[1] / e.room, `${e.id} budget denominator`);
    const q = await one(`SELECT COUNT(*) AS n, SUM(missing_fee_info) AS fees,
      SUM(suspected_duplicate) AS duplicates, SUM(missing_area) AS areas,
      SUM(missing_price) AS prices, SUM(missing_address) AS addresses,
      SUM(missing_district) AS districts FROM analytics.vw_batch_listing_quality WHERE batch_id=$1`, [e.id]);
    check(number(q.n) === e.n && number(q.fees) === e.fee && number(q.duplicates) === e.duplicate
      && number(q.areas) === e.missingArea && [q.prices,q.addresses,q.districts].every(v => number(v) === 0), `${e.id} quality flags`);
    const b = await one('SELECT * FROM analytics.vw_import_batch_quality WHERE batch_id=$1', [e.id]);
    check(number(b.total_rows) === e.n && number(b.accepted_rows) === e.n && number(b.rejected_rows) === 0,
      `${e.id} importer counts differ from raw counts`);
    near(b.acceptance_rate, 100, 'acceptance percent uses 0-100');
    near(b.acceptance_ratio, 1, 'acceptance ratio uses 0-1');
  }
  check(number((await one(`SELECT COUNT(*) AS n FROM analytics.vw_batch_market_price
    WHERE batch_id='batch_202612_02_real' AND price_basis='room' AND district='Cầu Giấy'`)).n) === 33, 'district filter sample');

  // Compile and execute the actual 30 chart definitions against every dataset.
  check(fixture.charts.length === 30, 'all 30 chart definitions present');
  for (const chart of fixture.charts) {
    const predicates = ["data_origin='real'", "batch_id='batch_202612_02_real'"];
    if (['vw_batch_market_price', 'vw_batch_affordability'].includes(chart.ds)) predicates.push("price_basis='room'");
    for (const f of chart.extra) {
      assert.equal(f.operator, 'IN');
      predicates.push(`${f.subject} IN (${f.comparator.map(v => Number(v)).join(',')})`);
    }
    let select, group = '';
    if (chart.typ === 'table') select = chart.cols.join(',');
    else {
      select = chart.metrics.map((m,i) => `(${m.sqlExpression}) AS metric_${i}`).join(',');
      if (chart.x) { select = chart.x + ',' + select; group = ' GROUP BY ' + chart.x; }
    }
    await db.query(`SELECT ${select} FROM analytics.${chart.ds} WHERE ${predicates.join(' AND ')}${group}`);
    checks++;
  }

  // Unpublished, unsuccessful, synthetic and empty batches never enter P/A/Q/B.
  for (const [id,status,origin,published] of [
    ['hidden_pending','pending','real',true], ['hidden_processing','processing','real',true],
    ['hidden_failed','failed','real',true], ['hidden_unpublished','succeeded','real',false],
    ['hidden_synthetic','succeeded','synthetic',true],
  ]) {
    await db.query(`INSERT INTO audit.ingest_batch
      (batch_id,schema_version,dataset_version,export_mode,data_origin,checksum,import_status,published_at,batch_no)
      VALUES ($1,'test','test','full',$2,repeat('a',64),$3,CASE WHEN $4 THEN now() END,100+(SELECT COUNT(*)::int FROM audit.ingest_batch))`,
      [id,origin,status,published]);
    await db.query(`INSERT INTO core.listing_snapshot
      (listing_id,batch_id,raw_ref,run_id,content_hash,collected_at,price_basis,is_representative,record_status)
      SELECT listing_id,$1,'test','test',repeat('a',64),now(),'room',true,'accepted'
      FROM core.listing LIMIT 1`, [id]);
  }
  await db.exec(`INSERT INTO audit.ingest_batch
    (batch_id,schema_version,dataset_version,export_mode,data_origin,checksum,import_status,published_at,batch_no)
    VALUES ('hidden_empty','test','test','full','real',repeat('a',64),'succeeded',now(),999);`);
  for (const name of datasets) {
    check(number((await one(`SELECT COUNT(*) AS n FROM analytics.${name} WHERE batch_id LIKE 'hidden_%'`)).n) === 0, `${name} publication isolation`);
  }

  // NULL prices, exact budget boundary, unknown basis, fee states and geo NULL.
  await db.exec(`INSERT INTO audit.ingest_batch
    (batch_id,schema_version,dataset_version,export_mode,data_origin,checksum,import_status,published_at,batch_no)
    VALUES ('edge_batch','test','test','full','real',repeat('b',64),'succeeded',now(),1000);`);
  const edgeRows = [
    ['below',2999999,'room',20,{electricity:{status:'free'}},'unknown','unique'],
    ['equal',3000000,'room',20,{water:{status:'included'}},'unknown','unique'],
    ['above',3000001,'room',20,{service:{status:'known'}},'unknown','suspected'],
    ['missing',null,'room',null,{},null,'unique'],
    ['person',1000000,'person',20,{},'unknown','unique'],
    ['unknown',1500000,'unknown',20,{},'unknown','unique'],
  ];
  for (const [key,rent,basis,area,fees,geo,duplicate] of edgeRows) {
    await db.query("INSERT INTO core.listing (listing_id,source_name,source_record_key,first_seen_at) VALUES ($1,'test',$2,now())", ['test:'+key,key]);
    await db.query(`INSERT INTO core.listing_snapshot
      (listing_id,batch_id,raw_ref,run_id,content_hash,collected_at,price_basis,is_representative,
       record_status,rent_vnd_month,area_m2,fees_json,geo_confidence,duplicate_status,quality_flags_json)
      VALUES ($1,'edge_batch','test','test',repeat('b',64),now()-interval '24 hours',$2,true,'accepted',
        $3,$4,$5::jsonb,$6,$7,'["POSSIBLE_DUPLICATE"]')`,
      ['test:'+key,basis,rent,area,JSON.stringify(fees),geo,duplicate]);
  }
  const edge = await one(`SELECT COUNT(*) AS n, SUM(valid_price) AS valid, SUM(affordable_3m) AS affordable,
    1.0*SUM(affordable_3m)/NULLIF(SUM(valid_price),0) AS rate
    FROM analytics.vw_batch_affordability WHERE batch_id='edge_batch' AND price_basis='room'`);
  check(number(edge.n) === 4 && number(edge.valid) === 3 && number(edge.affordable) === 2, 'NULL price excluded from budget denominator');
  near(edge.rate, 2/3, 'budget rate on edge sample');
  check((await one("SELECT affordable_3m FROM analytics.vw_batch_affordability WHERE batch_id='edge_batch' AND listing_id='test:unknown'")).affordable_3m === null, 'unknown basis never affordable');
  check((await one("SELECT price_range FROM analytics.vw_batch_market_price WHERE batch_id='edge_batch' AND listing_id='test:equal'")).price_range === '3m_to_under_4m', '3m boundary belongs to 3-4m band');
  const eq = await one("SELECT affordable_3m,affordable_3m_label FROM analytics.vw_batch_affordability WHERE batch_id='edge_batch' AND listing_id='test:equal'");
  check(eq.affordable_3m === 1 && eq.affordable_3m_label === 'Không quá 3 triệu', '3m boundary is affordable');
  const edgeQ = await one("SELECT SUM(suspected_duplicate) AS dup,SUM(missing_fee_info) AS fees FROM analytics.vw_batch_listing_quality WHERE batch_id='edge_batch'");
  check(number(edgeQ.dup) === 1 && number(edgeQ.fees) === 3, 'duplicate status and known/free/included fee definitions');
  const geo = await one("SELECT geo_confidence_label,freshness_hours FROM analytics.vw_batch_listing_quality WHERE batch_id='edge_batch' AND listing_id='test:missing'");
  check(geo.geo_confidence_label === 'Chưa rõ', 'NULL geo has visible Vietnamese label');
  near(geo.freshness_hours, 24, 'freshness measured in hours since collection');
  const empty = await one(`SELECT COUNT(DISTINCT listing_id) AS n,
    PERCENTILE_CONT(.5) WITHIN GROUP (ORDER BY rent_vnd_month) AS median,
    1.0*SUM(affordable_3m)/NULLIF(SUM(valid_price),0) AS rate
    FROM analytics.vw_batch_affordability WHERE batch_id='no_such_batch'`);
  check(number(empty.n) === 0 && empty.median === null && empty.rate === null, 'empty scope preserves NULL statistics');

  // Exclude rejected/nonrepresentative snapshots even inside a published batch.
  await db.exec("UPDATE core.listing_snapshot SET record_status='rejected' WHERE batch_id='edge_batch' AND listing_id='test:below'; UPDATE core.listing_snapshot SET is_representative=false WHERE batch_id='edge_batch' AND listing_id='test:above';");
  check(number((await one("SELECT COUNT(*) AS n FROM analytics.vw_batch_listing_quality WHERE batch_id='edge_batch'")).n) === 4, 'accepted representative scope');

  await db.exec(`INSERT INTO audit.import_issue(batch_id,error_code,error_message,severity) VALUES
    ('batch_202611_01_real','test','test','error'),('batch_202611_01_real','test','test','error'),
    ('batch_202611_01_real','test','test','warning');`);
  const audit = await one("SELECT * FROM analytics.vw_import_batch_quality WHERE batch_id='batch_202611_01_real'");
  check(number(audit.error_count) === 2 && number(audit.warning_count) === 1 && number(audit.accepted_rows) === 672, 'audit rows not multiplied by listings');
  check(!('district' in audit) && !('source_name' in audit) && !('room_type' in audit), 'audit dataset is whole-batch scope');

  // Shared admin access works without any bi_reader/bi_importer roles.
  await db.exec('ALTER TABLE core.listing_snapshot ENABLE ROW LEVEL SECURITY;');
  check(number((await one("SELECT COUNT(*) AS n FROM analytics.vw_batch_market_price WHERE batch_id='batch_202612_02_real'")).n) === 110, 'admin reads view with base-table RLS');
  check(number((await one('SELECT COUNT(*) AS n FROM core.listing_snapshot')).n) > 782, 'admin reads base tables');
  check((await one("SELECT has_table_privilege(current_user,'core.listing_snapshot','UPDATE') AS allowed")).allowed === true,
    'admin can update base tables');
  await db.exec("BEGIN; UPDATE core.listing_snapshot SET title='admin connection test' WHERE batch_id='edge_batch';");
  check(number((await one("SELECT COUNT(*) AS n FROM core.listing_snapshot WHERE batch_id='edge_batch' AND title='admin connection test'")).n) === 6,
    'admin write succeeds with RLS enabled');
  await db.exec('ROLLBACK; SET ROLE anon;');
  await assert.rejects(db.query('SELECT * FROM analytics.vw_batch_market_price'), /permission denied/); checks++;
  await db.exec('RESET ROLE; SET ROLE authenticated;');
  await assert.rejects(db.query('SELECT * FROM analytics.vw_batch_market_price'), /permission denied/); checks++;
  await db.exec('RESET ROLE;');
  // Re-deployment works after table RLS is enabled too.
  await db.exec(bundle);
  await db.exec(readFileSync(resolve(here, 'superset_reference_queries.sql'), 'utf8'));
  checks++;
  console.log(JSON.stringify({ status: 'PASS', checks, real_snapshots: 782, chart_definitions: 30,
    engine: (await one('SELECT version() AS v')).v, live_supabase_connection: false }, null, 2));
} finally {
  await db.close();
}
