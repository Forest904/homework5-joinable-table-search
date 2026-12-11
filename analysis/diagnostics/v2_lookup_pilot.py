"""Small descriptive V2 pilot lookup comparison; no cache control or browser timing."""
from pathlib import Path
import hashlib
import json
import time
import duckdb
from src.tables.table_catalog import TableCatalog, preview_rows

ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / 'data/processed/v2/v1/10k'
RAW = ROOT / 'data/raw/tables.json'
OUT = ROOT / 'results/validation/v2-1-lookup-local.json'

def main():
    catalog = TableCatalog(PILOT)
    with duckdb.connect() as con:
        ordered = con.execute('SELECT table_id, row_count, column_count, columns FROM read_parquet(?) ORDER BY row_count * column_count, table_id', [str(PILOT / 'catalog.parquet')]).fetchall()
    choices = [ordered[0], ordered[len(ordered)//2], ordered[-1]]
    cases = []
    with RAW.open('rb') as raw:
        for table_id, rows, columns, summaries in choices:
            samples = []
            for i in range(3):
                start = time.perf_counter(); table = catalog.get_table(table_id); parquet_ms = (time.perf_counter()-start)*1000
                start = time.perf_counter(); raw.seek(table['byte_offset']); line = raw.readline(); obj = json.loads(line); raw_ms = (time.perf_counter()-start)*1000
                if obj['_id']['$oid'] != table_id or hashlib.sha256(line).hexdigest() != table['source_line_sha256']:
                    raise ValueError('Raw identity or hash mismatch')
                start = time.perf_counter(); viewport, count = preview_rows(table, summaries); preview_ms = (time.perf_counter()-start)*1000
                samples.append({'repetition':i+1,'parquet_lookup_ms':parquet_ms,'raw_seek_read_json_ms':raw_ms,'preview_prepare_ms':preview_ms,'viewport_rows':len(viewport),'visible_columns':count})
            cases.append({'table_id':table_id,'row_count':rows,'column_count':columns,'samples':samples})
    result={'scope':'10k','selection':'minimum, median and maximum row_count * column_count; ties table_id','repetitions':3,'cache':'uncontrolled; first read and subsequent reads reported separately','limits':'Parquet includes locator search and row-group read; raw includes seek/read/JSON decode, not V2 projection. Preview preparation only; browser rendering not measured. Catalog initialization/hash verification excluded.','cases':cases}
    OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
