"""V2.1 read-only table explorer. No query builder, ranking or join yet."""

from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st
import yaml

from src.table_catalog import TableCatalog, group_label, preview_rows


@st.cache_resource(max_entries=4)
def open_catalog(path: str, manifest_mtime: int) -> TableCatalog:
    return TableCatalog(Path(path))


def main() -> None:
    st.title("Table Explorer V2.1")
    st.caption("Catalogo e anteprima. Query grafica, ranking e join non ancora disponibili.")
    config = yaml.safe_load((ROOT / "config/v2.yaml").read_text(encoding="utf-8"))
    scope = st.selectbox("Scope", ["full", "10k", "sample", "fixture"])
    if scope == "fixture":
        st.info("Fixture sintetica offline: non sono tabelle del corpus reale.")
    path = ROOT / config["output_root"] / scope
    manifest = path / "manifest.json"
    if not manifest.exists():
        st.warning("Artefatto V2 compatibile assente. Nessuna costruzione o fallback automatico.")
        return
    try:
        catalog = open_catalog(str(path), manifest.stat().st_mtime_ns)
        with st.form("catalog_search"):
            text = st.text_input("Titolo, source o header")
            submitted = st.form_submit_button("Cerca nel catalogo")
        if submitted:
            st.session_state["catalog_text"] = text
            st.session_state["catalog_page"] = 1
        page_number = int(st.number_input("Pagina catalogo", min_value=1, step=1, key="catalog_page"))
        page = catalog.search_tables(st.session_state.get("catalog_text", ""), offset=(page_number - 1) * 25)
        st.metric("Tabelle trovate", page.total)
        for group in page.groups:
            st.text(group)
            st.dataframe([{"ID": r["table_id"], "Righe": r["row_count"], "Colonne": r["column_count"]}
                          for r in page.items if group_label(r) == group], hide_index=True)
        if not page.items:
            return
        by_id = {r["table_id"]: r for r in page.items}
        selected = st.selectbox("Tabella (ID stabile)", list(by_id))
        table = catalog.get_table(selected)
        if table is None:
            raise ValueError("Tabella selezionata assente")
        st.text(group_label(table))
        st.caption(f"Lettura e decodifica dettagli: {catalog.last_read_ms:.2f} ms (esclude rendering).")
        st.warning("Anteprima sparsa: coordinate originali, header marcati e mancanti distinti.")
        show_empty = st.checkbox("Mostra colonne senza valori validi")
        row_page = int(st.number_input("Pagina righe", min_value=1, step=1))
        column_page = int(st.number_input("Pagina colonne", min_value=1, step=1))
        started = time.perf_counter()
        rows, count = preview_rows(table, by_id[selected]["columns"], row_offset=(row_page - 1) * 25,
                                   column_offset=(column_page - 1) * 10, show_empty=show_empty)
        st.caption(f"Colonne visibili nel filtro: {count}; coordinate fisiche totali: {table['column_count']}.")
        st.dataframe(rows, hide_index=True)
        st.caption(f"Preparazione e invio viewport lato Python: {(time.perf_counter()-started)*1000:.2f} ms; "
                   "non misura il completamento del rendering nel browser.")
    except (OSError, ValueError, KeyError) as exc:
        st.error(f"Catalogo non disponibile: {exc}")


if __name__ == "__main__":
    main()
