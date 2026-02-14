"""Streamlit app for Zurich Gemeinderat RAG system."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st

from src.rag import ask
from src.retriever import retrieve


st.set_page_config(
    page_title="Gemeinderat Zürich - RAG",
    page_icon="🏛️",
    layout="wide",
)

# Zurich coat of arms (blue and white diagonal split)
st.markdown(
    """
    <div style="text-align: center; margin-bottom: 0.5rem;">
        <svg width="80" height="80" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
            <rect width="100" height="100" rx="8" fill="#fff" stroke="#ccc" stroke-width="1"/>
            <clipPath id="shield">
                <path d="M10,10 H90 V70 Q90,90 50,95 Q10,90 10,70 Z"/>
            </clipPath>
            <g clip-path="url(#shield)">
                <rect x="10" y="10" width="80" height="85" fill="#ffffff"/>
                <polygon points="10,10 90,10 10,95" fill="#0053A1"/>
            </g>
            <path d="M10,10 H90 V70 Q90,90 50,95 Q10,90 10,70 Z" fill="none" stroke="#0053A1" stroke-width="2.5"/>
        </svg>
    </div>
    """,
    unsafe_allow_html=True,
)

st.title("Gemeinderat Zürich — Parlamentssuche")
st.markdown(
    "Durchsuchen Sie Geschäfte und Abstimmungen des Gemeinderats der Stadt Zürich "
    "seit Mai 2022 mit KI-gestützter Suche."
)

# Sidebar settings
with st.sidebar:
    st.header("Einstellungen")

    n_results = st.slider(
        "Anzahl Quellen",
        min_value=3,
        max_value=20,
        value=10,
        help="Wie viele Quellen für die Antwort herangezogen werden",
    )

    source_filter = st.selectbox(
        "Quellenfilter",
        options=["Alle", "Geschäfte", "Abstimmungen"],
        index=0,
        help="Nur bestimmte Quellentypen durchsuchen",
    )

    model = st.selectbox(
        "LLM Modell",
        options=["gpt-4o", "gpt-4o-mini"],
        index=0,
    )

    filter_map = {
        "Alle": None,
        "Geschäfte": "geschaeft",
        "Abstimmungen": "abstimmung",
    }

    st.divider()
    st.markdown("### Beispielfragen")
    example_questions = [
        "Wie hat die SP bei der Abstimmung über Energiekostenzulagen abgestimmt?",
        "Welche Postulate zum Thema Velo wurden eingereicht?",
        "Was sind die neuesten Weisungen des Hochbaudepartements?",
        "Wer hat gegen die Veloförderung gestimmt?",
        "Welche Geschäfte betreffen die Schulanlagen?",
    ]
    for q in example_questions:
        if st.button(q, key=f"example_{q[:20]}", use_container_width=True):
            st.session_state["question"] = q

# Main query interface
question = st.text_input(
    "Ihre Frage:",
    value=st.session_state.get("question", ""),
    placeholder="z.B. Wie hat die SVP beim Budget 2024 abgestimmt?",
)

if question:
    with st.spinner("Suche und Analyse..."):
        try:
            result = ask(
                question,
                n_results=n_results,
                source_filter=filter_map[source_filter],
                model=model,
            )

            # Answer
            st.markdown("### Antwort")
            st.markdown(result["answer"])

            # Sources
            if result["sources"]:
                st.markdown("### Quellen")
                cols = st.columns(min(len(result["sources"]), 3))
                for i, src in enumerate(result["sources"]):
                    with cols[i % 3]:
                        st.markdown(
                            f"**{src['gr_nr']}**  \n"
                            f"{src['titel'][:80]}  \n"
                            f"*{src['source_type']}* | {src['datum']}"
                        )

            # Voting details (expandable)
            vote_chunks = [
                c for c in result["chunks"]
                if c["metadata"].get("source") == "abstimmung"
                and c["metadata"].get("has_individual_votes") == True  # noqa: E712
            ]
            if vote_chunks:
                with st.expander("Abstimmungsdetails anzeigen", expanded=False):
                    for chunk in vote_chunks:
                        meta = chunk["metadata"]
                        st.markdown(
                            f"**{meta.get('abstimmungstitel', '')}**  \n"
                            f"GR-Nr: {meta.get('gr_nr', '')} | "
                            f"Datum: {meta.get('sitzung_datum', '')}  \n"
                            f"Resultat: {meta.get('schlussresultat', '')} "
                            f"(Ja: {meta.get('anzahl_ja', '?')}, "
                            f"Nein: {meta.get('anzahl_nein', '?')})"
                        )
                        st.text(chunk["text"][-1000:])  # Show vote breakdown
                        st.divider()

            # Raw chunks (expandable)
            with st.expander("Alle Quellen anzeigen", expanded=False):
                for i, chunk in enumerate(result["chunks"]):
                    meta = chunk["metadata"]
                    st.markdown(
                        f"**Quelle {i+1}** — {meta.get('source', '').upper()} "
                        f"{meta.get('gr_nr', '')} "
                        f"(Distanz: {chunk['distance']:.3f})"
                    )
                    st.text(chunk["text"][:500])
                    st.divider()

        except ValueError as e:
            st.error(str(e))
        except Exception as e:
            st.error(f"Fehler: {e}")

# Footer
st.divider()
st.caption(
    "Datenquelle: PARIS API des Gemeinderats der Stadt Zürich | "
    "Daten seit 4. Mai 2022 | "
    "Embeddings: multilingual-e5-small | LLM: OpenAI"
)
