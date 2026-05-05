# --- IMPORTS ---
import tempfile
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from intention import (
    voer_voorspelling_uit,
    speech_to_text,
    get_geldige_locaties,
    tekst_naar_intent,
    get_engine
)

# --- FUNCTIES ---
def process_audio():
    audio = st.session_state.audio_input
    if audio is None:
        return
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        tmp.write(audio.read())
        tmp_path = tmp.name
    text = speech_to_text(tmp_path)
    st.session_state.text = text

def plot_weersvoorspelling(df: pd.DataFrame):

    # df heeft kolommen: datum | voorspelling | mae
    # die komen al klaar uit voorspel_weer() in intention.py

    fig = go.Figure()

    # Voorspelde temperatuur lijn
    fig.add_trace(go.Scatter(
        x=pd.to_datetime(df["datum"]).dt.strftime("%Y-%m-%d"),
        y=df["voorspelling"],
        mode="lines+markers",
        name="Temperatuur (°C)",
        line=dict(color="orange", width=2),
        marker=dict(size=8),
    ))

    fig.update_layout(
        xaxis_title="Datum",
        yaxis_title="Temperatuur (°C)",
        height=400
    )

    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Gemiddelde MAE: **{df['mae'].mean():.2f}°C**")



def plot_fietsers_voorspelling(df: pd.DataFrame):
    st.line_chart(df.set_index("date")[["predicted_count", "observed_count"]])


def plot_blue_bikes_voorspelling(df: pd.DataFrame):
    pass


engine   = get_engine()
locaties = get_geldige_locaties(engine)


#  DASHBOARD / UI deel

st.title("Voorspellingen - spreek je vraag in")

st.divider()

# --- 1. AUDIO INPUT ---
st.markdown("### 1️⃣ Stel je vraag")

col_audio, col_text = st.columns(2)

with col_audio:
    st.audio_input(
        "Start opname",
        sample_rate=16000,
        key="audio_input",
        help="Druk op de microfoon om je stem op te nemen, wacht een seconde voor je begint te spreken.",
        on_change=process_audio
    )

with col_text:
    typed = st.text_input(
        "Of typ je vraag",
        placeholder="geef weervoorspelling in melle voor komende 3 dagen",
        key="typed_input"
    )
    if st.button("Verstuur", key="submit_text"):
        if typed.strip():
            st.session_state.text = typed.strip()

# --- 2. INTENTIE ---
if "text" in st.session_state and st.session_state.text:
    tekst = st.session_state.text

    st.divider()
    st.markdown("### 2️⃣ Intentie")
    st.info(f"📝 Transcript: **{tekst}**")

    intent = tekst_naar_intent(tekst, locaties)

    col1, col2, col3 = st.columns(3)
    col1.metric("Type",    intent.get("intent", "—").capitalize())
    col2.metric("Locatie", str(intent.get("locatie", "—")).upper())
    col3.metric("Dagen",   str(intent.get("dagen", "—")))


    if intent.get("dagen") is not None:
        if not (1 <= intent["dagen"] <= 7):
            st.error("⚠️ Voorspelling moet tussen 1 en 7 dagen zijn, probeer opnieuw.")
            st.stop()

    # --- 3. VOORSPELLING / PLOT ---
    if intent.get("intent") and intent.get("locatie"):
        st.divider()
        st.markdown("### 3️⃣ Voorspelling")

        with st.spinner("Bezig met voorspellen..."):
            result = voer_voorspelling_uit(intent, engine)

        if intent["intent"] == "weer":
            plot_weersvoorspelling(result)
        elif intent["intent"] == "fietsers":
            plot_fietsers_voorspelling(result)
        elif intent["intent"] == "blue_bikes":
            plot_blue_bikes_voorspelling(result)
        else:
            st.error(f"Onbekende intent: *{intent['intent']}*")
    else:
        st.warning("Vraag niet begrepen, probeer opnieuw.")
