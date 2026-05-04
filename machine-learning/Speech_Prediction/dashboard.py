# --- IMPORTS ---
import tempfile
import numpy as np
import pandas as pd
import streamlit as st
from intention import voer_voorspelling_uit, speech_to_text, get_geldige_locaties, tekst_naar_intent, get_engine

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


# --- STREAMLIT DASHBORD ---
st.title("Hello World!") # of st.write("# Hello World!")

with st.sidebar:
    st.header("Ayup!")
    st.text("This is text", text_alignment="right")
    st.write("This is write")

st.header("Header with rainbow divider", divider='rainbow')

st.audio_input("Audio input:",
                sample_rate=16000,
                key="audio_input",
                help="Druk op de microfoon om je stem op te nemen, wacht een seconde voor je begint te spreken.",
                on_change=process_audio
)

# process het commando en toon de output
if "text" in st.session_state:
    tekst = st.session_state.text
    st.write(f"Gedetecteerde audio: :blue[{tekst}]")

    # Databank connectie vastleggen, geldige locaties ophalen en intentie van het commando vinden
    engine   = get_engine()
    locaties = get_geldige_locaties(engine)
    intent   = tekst_naar_intent(tekst, locaties)
    st.write("Gevonden intentie, locatie en aantal dagen:\n", intent)

    # Voorspellen aan de hand van de intentie
    if intent["intent"] and intent["locatie"]:
        result = voer_voorspelling_uit(intent, engine)
        st.write("Voorspelde DataFrame:\n", result)
    else:
        st.write(":red[Vraag niet begrepen, probeer opnieuw.]")
