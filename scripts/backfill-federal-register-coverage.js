'use strict';

const fs = require('node:fs/promises');
const { archiveRows } = require('./lib/federal-register-coverage');
const { requireEnv, supabaseGet, supabaseUpsert } = require('./lib/sync-utils');

async function backfill(rows, { apply, get = supabaseGet, upsert = supabaseUpsert }) {
  const result = { apply, candidates: rows.length, present: 0, missing: [], inserted: 0 };
  for (let offset = 0; offset < rows.length; offset += 50) {
    const batch = rows.slice(offset, offset + 50);
    const existing = await get('regulations', {
      select: 'document_number',
      document_number: `in.(${batch.map(row => row.document_number).join(',')})`,
    });
    const known = new Set(existing.map(row => row.document_number));
    const missing = batch.filter(row => !known.has(row.document_number));
    result.present += known.size;
    result.missing.push(...missing.map(row => ({
      document_number: row.document_number,
      document_type: row.document_type,
      publication_date: row.publication_date,
      title: row.title,
      source_url: row.federal_register_url,
    })));
    if (apply && missing.length) {
      // 동시에 수집되거나 중단 후 재실행되어도 같은 원문을 덮어쓰지 않는다.
      const inserted = await upsert('regulations', missing, 'document_number', 'resolution=ignore-duplicates,return=representation');
      result.inserted += inserted.length;
    }
  }
  return result;
}

async function main() {
  const [manifestPath, flag, ...extra] = process.argv.slice(2);
  if (!manifestPath || (flag && flag !== '--apply') || extra.length) {
    throw new Error('사용법: node scripts/backfill-federal-register-coverage.js <govinfo.json> [--apply]');
  }
  requireEnv('SUPABASE_URL');
  requireEnv('SUPABASE_SERVICE_ROLE_KEY');
  const manifest = JSON.parse(await fs.readFile(manifestPath, 'utf8'));
  if (manifest.source !== 'govinfo.gov') throw new Error('GovInfo XML 추출 결과가 필요합니다.');
  const result = await backfill(archiveRows(manifest.documents), { apply: flag === '--apply' });
  console.log(JSON.stringify({ issue_count: manifest.issue_count, first_issue: manifest.first_issue,
    last_issue: manifest.last_issue, ...result }, null, 2));
}

if (require.main === module) {
  main().catch(error => {
    const status = String(error.message || '').match(/\bHTTP (\d{3})\b/)?.[1];
    console.error(status ? `GovInfo 백필 실패 (HTTP ${status})` : error.message);
    process.exitCode = 1;
  });
}

module.exports = { backfill };
