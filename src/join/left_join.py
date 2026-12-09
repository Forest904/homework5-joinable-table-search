"""Bounded left join over sparse persisted tables; no modifications to sources."""
from collections import defaultdict
from dataclasses import dataclass
import csv
import io
from src.data.preprocessing import normalize_value
from src.tables.table_catalog import preview_row_indices

@dataclass(frozen=True)
class JoinPlan:
    source: dict
    destination: dict
    source_key: int
    destination_key: int
    attributes: tuple[int, ...]
    source_rows: tuple[int, ...]
    destination_rows: tuple[int, ...]
    index: dict
    estimated_rows: int


def _columns(table):
    return {col['column_index']: col for col in table['columns']}


def _values(col):
    return {cell['row_index']: cell['text'] if not cell['is_header'] and cell['text_status'] in {'present', 'blank'} else None for cell in col['cells']}


def plan_join(source, destination, source_key, destination_key, attributes):
    sc, dc = _columns(source), _columns(destination)
    if source_key not in sc or destination_key not in dc or any(i not in dc for i in attributes):
        raise ValueError('Colonna di join o attributo non valido.')
    if len(set(attributes)) != len(attributes) or not attributes:
        raise ValueError('Selezionare almeno un attributo destinazione distinto.')
    src_rows = tuple(preview_row_indices(source, 0, source['row_count']))
    dst_rows = tuple(preview_row_indices(destination, 0, destination['row_count']))
    src_values, dst_values = _values(sc[source_key]), _values(dc[destination_key])
    index = defaultdict(list)
    for row in dst_rows:
        key = normalize_value(dst_values.get(row))
        if key is not None:
            index[key].append(row)
    count = sum(max(1, len(index.get(normalize_value(src_values.get(row)), ()))) for row in src_rows)
    return JoinPlan(source, destination, source_key, destination_key, tuple(attributes), src_rows, dst_rows, dict(index), count)


def iter_join(plan):
    sc, dc = _columns(plan.source), _columns(plan.destination)
    source_data = {idx: _values(col) for idx, col in sc.items()}
    target_data = {idx: _values(dc[idx]) for idx in plan.attributes}
    for row in plan.source_rows:
        key = normalize_value(source_data[plan.source_key].get(row))
        matches = plan.index.get(key, ()) if key is not None else ()
        for dest_row in matches or (None,):
            yield [source_data[idx].get(row) for idx in sc] + [target_data[idx].get(dest_row) if dest_row is not None else None for idx in plan.attributes]


def headers(plan):
    sc, dc = _columns(plan.source), _columns(plan.destination)
    return [f"source_{idx}: {col['header'] or '(senza header)'}" for idx, col in sc.items()] + [f"dest_{idx}: {dc[idx]['header'] or '(senza header)'}" for idx in plan.attributes]


def preview(plan, limit=50):
    if type(limit) is not int or limit <= 0:
        raise ValueError('Limite anteprima non valido.')
    from itertools import islice
    if min(limit, plan.estimated_rows) * len(headers(plan)) > 100000:
        raise ValueError("Anteprima oltre 100.000 celle; selezionare una tabella più piccola.")
    return [dict(zip(headers(plan), row)) for row in islice(iter_join(plan), limit)]


def export_csv(plan, max_rows=100000):
    if plan.estimated_rows > max_rows:
        raise ValueError(f'Esportazione oltre il limite di {max_rows} righe; nessun troncamento.')
    if plan.estimated_rows * len(headers(plan)) > 1000000:
        raise ValueError('Export oltre un milione di celle; nessun troncamento.')
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(headers(plan))
    for row in iter_join(plan):
        writer.writerow(row)
        if output.tell() > 16 * 1024 * 1024:
            raise ValueError('Export oltre il limite di 16 Mi caratteri; nessun troncamento.')
    return output.getvalue()
