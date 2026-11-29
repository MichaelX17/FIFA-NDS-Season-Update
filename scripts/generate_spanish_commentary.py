#!/usr/bin/env python3
"""
generate_spanish_commentary.py - Generates all 55 high-energy, authentic Spain Spanish
(Castellano) football broadcast commentary clips for the 55 *_GER slots (STRM idx 561..615)
in FIFA 27 NDS sound_data.sdat.

Audio production pipeline:
  - Authentic Spain Spanish (es-ES-AlvaroNeural) with punchy, rapid-fire live Spanish
    football broadcast phrasing (Cadena COPE / Movistar+ style)
  - Two-voice Spain broadcast booth (Carlos & Javier) for both match intros (582 & 583)
  - Clean vowel-core sustain on Goal calls ("¡GOOOOL!") without consonant smearing
  - Tight internal pause compression (eliminates lazy TTS gaps between sentences)
  - Live Sennheiser broadcast headset DSP: masculine chest punch (230Hz), vocal grit
    presence (2.2kHz + 4.3kHz), 6:1 broadcast compression, warm tanh harmonic drive,
    micro press-box booth reflection, and subtle authentic stadium mic bleed extracted
    directly from FIFA's own sound_data.sdat!
"""

import asyncio
import math
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
import edge_tts

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inject_spanish_commentary import decode_strm_ima

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = WORKSPACE_ROOT / "data_26_27" / "audio_es"
SDAT_ORIG = WORKSPACE_ROOT / "extracted" / "data" / "DATA" / "sound_data.sdat"

VOICE_LEAD = "es-ES-AlvaroNeural"

# Segment tuple: (text, rate, pitch, is_analyst, goal_sustain)
# Mood/bleed tag: 'goal' (celebratory stadium bleed), 'hype' (high energy), 'live' (standard play-by-play), 'calm' (booth wrap-up)
SPANISH_SCRIPTS: list[tuple[int, str, str, list[tuple[str, str, str, bool, bool]]]] = [
    (561, "XSND_C_CARD_YELLOW_2_GER", "hype", [
        ("¡Ojo! ¡Tarjeta amarilla clarísima! ¡Entrada muy a destiempo, el árbitro no lo ha dudado ni un segundo!", "+21%", "+11Hz", False, False),
    ]),
    (562, "XSND_C_CHALLENGE_BAD_HARD_0_GER", "hype", [
        ("¡Uy, qué entrada más dura! ¡Se ha pasado de frenada!", "+23%", "+12Hz", False, False),
    ]),
    (563, "XSND_C_CHALLENGE_BAD_REAR_0_GER", "hype", [
        ("¡Entrada por detrás, totalmente innecesaria! ¡El colegiado señala la falta al instante!", "+21%", "+10Hz", False, False),
    ]),
    (564, "XSND_C_CHALLENGE_BAD_SLIDE_0_GER", "hype", [
        ("¡Se tira abajo con todo! ¡Derriba al rival, falta de libro!", "+22%", "+11Hz", False, False),
    ]),
    (565, "XSND_C_CHALLENGE_CLEAN_0_GER", "live", [
        ("¡Qué limpio al corte! ¡Le roba el balón sin hacer falta, qué clase defendiendo!", "+20%", "+9Hz", False, False),
    ]),
    (566, "XSND_C_CHALLENGE_GOOD_SLIDE_0_GER", "hype", [
        ("¡Gran segada al balón! ¡Impecable!", "+22%", "+11Hz", False, False),
    ]),
    (567, "XSND_C_CHALLENGE_REGAIN_0_GER", "live", [
        ("¡Buena recuperación! ¡Roba y sale a la contra!", "+21%", "+9Hz", False, False),
    ]),
    (568, "XSND_C_CHALLENGE_REGAIN_1_GER", "live", [
        ("¡Le quita la cartera con muchísima clase!", "+20%", "+8Hz", False, False),
    ]),
    (569, "XSND_C_CHALLENGE_REGAIN_2_GER", "live", [
        ("¡Recupera la posesión!", "+22%", "+10Hz", False, False),
    ]),
    (570, "XSND_C_CHALLENGE_YELLOW_CARD_0_GER", "live", [
        ("¡Ahí está la cartulina amarilla! ¡A partir de ahora tendrá que andarse con muchísimo ojo en cada entrada!", "+18%", "+8Hz", False, False),
    ]),
    (571, "XSND_C_CHALLENGE_RED_CARD_0_GER", "hype", [
        ("¡Roja directa! ¡A la calle! ¡El árbitro le enseña el camino de los vestuarios, deja a su equipo con diez!", "+22%", "+12Hz", False, False),
    ]),
    (572, "XSND_C_CLEARANCE_GENERAL_0_GER", "live", [
        ("¡Despeja el peligro la defensa!", "+22%", "+10Hz", False, False),
    ]),
    (573, "XSND_C_CORNER_GENERIC_0_GER", "live", [
        ("¡Saque de esquina!", "+22%", "+11Hz", False, False),
    ]),
    (574, "XSND_C_FOUL_FOUL_0_GER", "live", [
        ("¡Falta! ¡El árbitro detiene el juego!", "+20%", "+9Hz", False, False),
    ]),
    (575, "XSND_C_GOAL_GENERIC_0_GER", "goal", [
        ("¡Gol!", "+4%", "+15Hz", False, True),
        ("¡Qué golazo! ¡Al fondo de la red!", "+23%", "+13Hz", False, False),
    ]),
    (576, "XSND_C_GOAL_GENERIC_1_GER", "goal", [
        ("¡Gol!", "+2%", "+16Hz", False, True),
    ]),
    (577, "XSND_C_GOAL_GENERIC_2_GER", "goal", [
        ("¡Gol!", "+6%", "+15Hz", False, True),
        ("¡Adentro! ¡Qué definición espectacular!", "+24%", "+13Hz", False, False),
    ]),
    (578, "XSND_C_GOAL_KICK_CALL_0_GER", "live", [
        ("¡Saque de puerta!", "+19%", "+7Hz", False, False),
    ]),
    (579, "XSND_C_HALF_TIME_GENERIC_0_GER", "calm", [
        ("¡Suena el silbato, final de la primera parte! ¡Cuarenta y cinco minutos frenéticos, nos vamos al descanso!", "+16%", "+6Hz", False, False),
    ]),
    (580, "XSND_C_INJURY_CLEAN_0_GER", "live", [
        ("¡Uf, entrada al límite del reglamento! ¡Pero el árbitro dice que sigan jugando!", "+20%", "+9Hz", False, False),
    ]),
    (581, "XSND_C_INJURY_FREE_KICK_0_GER", "hype", [
        ("¡Falta clarísima y ojo que el jugador se duele sobre el césped! ¡Y el colegiado no saca ni amarilla!", "+19%", "+9Hz", False, False),
    ]),
    (582, "XSND_C_INTRO_GENERIC_0_GER", "live", [
        ("¡Hola, qué tal! ¡Muy buenas a todos y bienvenidos a un partidazo apasionante! ¡Dos equipos dispuestos a dejárselo absolutamente todo sobre el césped, Javier!", "+18%", "+8Hz", False, False),
        ("¡Tienes toda la razón, Carlos! ¡Hoy no hay margen para especular! ¡Los dos conjuntos salen a morder desde el minuto uno y el estadio es una auténtica caldera!", "+13%", "-14Hz", True, False),
    ]),
    (583, "XSND_C_INTRO_GENERIC_1_GER", "live", [
        ("¡Bienvenidos al estadio! ¡Ambiente de noche grande en las gradas, la afición está volcada para disfrutar de este choque! ¿Cómo ves a los dos equipos, Javier?", "+18%", "+8Hz", False, False),
        ("¡Con muchísima tensión y ambición, Carlos! ¡El público llevaba tiempo esperando ver a estas estrellas frente a frente, y hoy se acabó el tiempo de las pruebas: toca salir a ganar desde el pitido inicial!", "+13%", "-14Hz", True, False),
    ]),
    (584, "XSND_C_KEEPER_SAVE_0_GER", "hype", [
        ("¡Paradón! ¡Qué mano milagrosa acaba de sacar el portero! ¡Sensacional!", "+23%", "+13Hz", False, False),
    ]),
    (585, "XSND_C_KEEPER_SAVE_1_GER", "hype", [
        ("¡Qué gran parada del guardameta!", "+23%", "+12Hz", False, False),
    ]),
    (586, "XSND_C_KEEPER_SAVE_2_GER", "live", [
        ("¡Ataja segurísimo bajo palos!", "+21%", "+10Hz", False, False),
    ]),
    (587, "XSND_C_MISS_BAR_IN_0_GER", "hype", [
        ("¡Al larguero! ¡Madre mía, qué trallazo!", "+24%", "+14Hz", False, False),
    ]),
    (588, "XSND_C_MISS_WIDE_2_GER", "hype", [
        ("¡Uy, se marcha fuera por centímetros! ¡Qué ocasión clarísima acaba de perdonar!", "+22%", "+11Hz", False, False),
    ]),
    (589, "XSND_C_OFFSIDE_FAR_0_GER", "live", [
        ("¡Bandera arriba del asistente! ¡Fuera de juego clarísimo, arrancó muy adelantado!", "+20%", "+9Hz", False, False),
    ]),
    (590, "XSND_C_OFFSIDE_CLOSE_0_GER", "live", [
        ("¡Fuera de juego justísimo! ¡Al límite, pero el linier levantó el banderín!", "+20%", "+9Hz", False, False),
    ]),
    (591, "XSND_C_POSSESSION_GENERIC_0_GER", "live", [
        ("¡Mueven el balón de lado a lado con mucho criterio!", "+19%", "+8Hz", False, False),
    ]),
    (592, "XSND_C_OUTRO_GEN_WON_0_GER", "goal", [
        ("¡Pitido final! ¡Victoria merecidísima! ¡Explosión de alegría en la grada, jugadores y entrenador lo celebran por todo lo alto!", "+18%", "+10Hz", False, False),
    ]),
    (593, "XSND_C_OUTRO_GEN_DREW_1_GER", "calm", [
        ("¡Se acabó el encuentro! ¡Reparto de puntos tras un duelo intensísimo hasta el último suspiro!", "+17%", "+7Hz", False, False),
    ]),
    (594, "XSND_C_OUTRO_GEN_LOST_0_GER", "calm", [
        ("¡Final del partido! ¡Dura derrota sobre el césped! ¡Caras largas y enorme decepción al marcharse hacia el túnel de vestuarios!", "+15%", "+4Hz", False, False),
    ]),
    (595, "XSND_C_PASS_GOOD_0_GER", "live", [
        ("¡Qué pase filtrado más bueno! ¡Rompe líneas!", "+22%", "+10Hz", False, False),
    ]),
    (596, "XSND_C_PASS_KEEPER_0_GER", "live", [
        ("¡Juega atrás con su portero!", "+20%", "+7Hz", False, False),
    ]),
    (597, "XSND_C_PASS_LOB_0_GER", "hype", [
        ("¡Balón picado por encima de la defensa! ¡Qué calidad!", "+22%", "+11Hz", False, False),
    ]),
    (598, "XSND_C_PENALTY_GOAL_0_GER", "goal", [
        ("¡Gol!", "+4%", "+15Hz", False, True),
        ("¡Imparable desde los once metros!", "+23%", "+13Hz", False, False),
    ]),
    (599, "XSND_C_PENALTY_HIGH_0_GER", "hype", [
        ("¡A las nubes! ¡La ha mandado por encima del travesaño! ¡Qué fallo tremendo desde el punto de penalti!", "+22%", "+12Hz", False, False),
    ]),
    (600, "XSND_C_PENALTY_SAVE_0_GER", "hype", [
        ("¡Lo paró! ¡Lo paró el portero! ¡Qué reflejos!", "+24%", "+14Hz", False, False),
    ]),
    (601, "XSND_C_PENALTY_WAIT_0_GER", "calm", [
        ("¡Máxima concentración antes de lanzar!", "+16%", "+6Hz", False, False),
    ]),
    (602, "XSND_C_PENALTY_WIDE_0_GER", "hype", [
        ("¡Fuera! ¡El penalti se marcha desviado!", "+23%", "+12Hz", False, False),
    ]),
    (603, "XSND_C_SHOOTOUT_INTRO_0_GER", "hype", [
        ("¡Todo se decide en la tanda de penaltis! ¡Nervios a flor de piel en el estadio!", "+19%", "+10Hz", False, False),
    ]),
    (604, "XSND_C_SHOOTOUT_TO_LOSE_0_GER", "hype", [
        ("¡Mucha atención! ¡Si falla este lanzamiento, se acabó el partido!", "+20%", "+10Hz", False, False),
    ]),
    (605, "XSND_C_SHOOTOUT_TO_WIN_0_GER", "hype", [
        ("¡Ojo! ¡Si marca ahora mismo, se llevan la victoria!", "+22%", "+12Hz", False, False),
    ]),
    (606, "XSND_C_SHOT_GENERIC_0_GER", "hype", [
        ("¡Disparo a puerta!", "+24%", "+12Hz", False, False),
    ]),
    (607, "XSND_C_SPECIAL_MOVE_HEADER_0_GER", "hype", [
        ("¡Remate de cabeza tremendo!", "+23%", "+12Hz", False, False),
    ]),
    (608, "XSND_C_SPECIAL_MOVE_VOLLEY_0_GER", "hype", [
        ("¡Volea espectacular!", "+24%", "+13Hz", False, False),
    ]),
    (609, "XSND_C_SUBS_GENERIC_0_GER", "live", [
        ("¡Movimiento en el banquillo, hay cambio en el terreno de juego!", "+19%", "+8Hz", False, False),
    ]),
    (610, "XSND_C_THROW_CALL_0_GER", "live", [
        ("¡Saque de banda!", "+21%", "+8Hz", False, False),
    ]),
    (611, "XSND_C_TIME_FULL_TIME_GENERIC_0_GER", "hype", [
        ("¡Suena el pitido final! ¡Se terminó el partido!", "+20%", "+10Hz", False, False),
    ]),
    (612, "XSND_C_TIME_START_0_GER", "hype", [
        ("¡Rueda el balón! ¡Comienza el partido!", "+22%", "+12Hz", False, False),
    ]),
    (613, "XSND_C_REPLAY_GOAL_0_GER", "live", [
        ("¡Vamos a ver de nuevo la repetición de este auténtico golazo!", "+18%", "+8Hz", False, False),
    ]),
    (614, "XSND_C_REPLAY_OFFSIDE_0_GER", "live", [
        ("¡Ahí tenemos la repetición del fuera de juego, acierto total del asistente!", "+18%", "+7Hz", False, False),
    ]),
    (615, "XSND_C_REPLAY_OWN_GOAL_0_GER", "live", [
        ("¡Qué jugada más desafortunada en propia puerta! ¡Vamos a verla repetida!", "+17%", "+6Hz", False, False),
    ]),
]


def extract_stadium_beds(td: Path) -> tuple[Path, Path]:
    """Extract steady stadium murmur & celebratory goal roar from FIFA 11's own sound_data.sdat."""
    sdat = SDAT_ORIG.read_bytes()
    info_off, _, fat_off = struct.unpack_from("<III", sdat, 0x18)
    io = struct.unpack_from("<I", sdat, info_off + 8 + 7 * 4)[0]

    def dump_strm(strm_idx: int, out_wav: Path, trim_sec: tuple[float, float] | None = None):
        eoff = struct.unpack_from("<I", sdat, info_off + io + 4 + strm_idx * 4)[0]
        fid = struct.unpack_from("<H", sdat, info_off + eoff)[0]
        foff, fsz = struct.unpack_from("<II", sdat, fat_off + 12 + fid * 16)
        sr, pcm = decode_strm_ima(sdat[foff : foff + fsz])
        if trim_sec:
            a, b = int(trim_sec[0] * sr), int(trim_sec[1] * sr)
            pcm = pcm[a:min(b, len(pcm))]
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
            wf.writeframes(struct.pack(f"<{len(pcm)}h", *pcm))

    # STRM idx 7 = XSND_GOAL (11s crowd roar), idx 17 = XSND_CHANT00 (8s steady stadium atmosphere)
    goal_bed = td / "bed_goal.wav"
    amb_bed = td / "bed_amb.wav"
    dump_strm(7, goal_bed, (0.4, 8.5))
    dump_strm(17, amb_bed, (1.0, 6.5))
    return amb_bed, goal_bed


def stretch_goal_vowel_clean(in_wav: Path, out_wav: Path) -> None:
    """
    Stretch ONLY the pure steady 'O' vowel core of '¡Gol!' using ffmpeg atempo
    (clean WSOLA phase-preserving stretch, zero double-syllable stutter!) while
    preserving the crisp 'G' attack and 'L' ending.
    """
    with wave.open(str(in_wav), "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    pcm = list(struct.unpack(f"<{len(raw)//2}h", raw))
    n = len(pcm)
    if n < 2500:
        out_wav.write_bytes(in_wav.read_bytes())
        return

    # Find peak energy center (the pure 'O' vowel, safely away from 'G' onset and 'L' tail)
    peak_i = max(range(int(n * 0.15), int(n * 0.65)), key=lambda i: abs(pcm[i]))
    i_on = max(int(n * 0.18), peak_i - int(sr * 0.04))
    i_off = min(int(n * 0.56), peak_i + int(sr * 0.07))
    if i_off - i_on < 600:
        out_wav.write_bytes(in_wav.read_bytes())
        return

    onset = pcm[:i_on]
    core = pcm[i_on:i_off]
    tail = pcm[i_off:]

    with tempfile.TemporaryDirectory() as td:
        c_in = Path(td) / "core.wav"
        c_out = Path(td) / "core_st.wav"
        with wave.open(str(c_in), "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
            wf.writeframes(struct.pack(f"<{len(core)}h", *core))
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(c_in), "-af", "atempo=0.50", "-ac", "1", "-ar", str(sr), "-sample_fmt", "s16", str(c_out)],
            check=True,
        )
        with wave.open(str(c_out), "rb") as wf:
            raw_st = wf.readframes(wf.getnframes())
        core_st = list(struct.unpack(f"<{len(raw_st)//2}h", raw_st))

    # Smooth 8ms Hann crossfades at both splice boundaries
    xf = min(180, len(onset), len(core_st) // 3, len(tail))
    res = list(onset)
    for k in range(xf):
        w = 0.5 * (1.0 - math.cos(math.pi * k / xf))
        res[-xf + k] = int(res[-xf + k] * (1.0 - w) + core_st[k] * w)
    res.extend(core_st[xf:])
    for k in range(xf):
        w = 0.5 * (1.0 - math.cos(math.pi * k / xf))
        res[-xf + k] = int(res[-xf + k] * (1.0 - w) + tail[k] * w)
    res.extend(tail[xf:])

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(struct.pack(f"<{len(res)}h", *res))


async def synth_segment(text: str, rate: str, pitch: str, out_mp3: Path) -> None:
    comm = edge_tts.Communicate(text, VOICE_LEAD, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def postprocess_broadcast(
    seg_files: list[tuple[Path, bool, bool]],
    mood: str,
    amb_bed: Path,
    goal_bed: Path,
    out_wav: Path,
) -> tuple[float, float]:
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        proc_wavs: list[Path] = []
        for idx, (mp3_p, is_analyst, goal_sustain) in enumerate(seg_files):
            pw = tdp / f"seg_{idx}.wav"
            # Aggressively trim leading/trailing AND compress lazy internal pauses to <=65ms!
            af_trim = (
                "silenceremove=start_periods=1:start_silence=0.01:start_threshold=-40dB:"
                "stop_periods=-1:stop_duration=0.065:stop_threshold=-38dB"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3_p), "-af", af_trim, "-ac", "1", "-ar", "22767", "-sample_fmt", "s16", str(pw)],
                check=True,
            )
            if goal_sustain:
                gw = tdp / f"seg_{idx}_sustain.wav"
                stretch_goal_vowel_clean(pw, gw)
                pw = gw

            # Apply distinct vocal timbre per speaker (lead narrator vs deeper baritone analyst)
            vw = tdp / f"seg_{idx}_vox.wav"
            if is_analyst:
                af_vox = (
                    "highpass=f=100,lowpass=f=8800,"
                    "equalizer=f=200:t=q:w=1.1:g=4.0,"
                    "equalizer=f=2400:t=q:w=1.2:g=3.2,"
                    "acompressor=threshold=-22dB:ratio=4.5:attack=2:release=45:makeup=4,"
                    "asoftclip=type=tanh:threshold=0.72"
                )
            else:
                # High-energy Spanish stadium broadcast headset mic (masculine chest + vocal bite + shout saturation)
                af_vox = (
                    "highpass=f=125,lowpass=f=9000,"
                    "equalizer=f=230:t=q:w=1.1:g=3.5,"
                    "equalizer=f=2200:t=q:w=1.1:g=5.2,"
                    "equalizer=f=4300:t=q:w=1.3:g=3.2,"
                    "acompressor=threshold=-23dB:ratio=6:attack=1.5:release=35:makeup=6,"
                    "asoftclip=type=tanh:threshold=0.65"
                )
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(pw), "-af", af_vox, "-ac", "1", "-ar", "22767", "-sample_fmt", "s16", str(vw)],
                check=True,
            )
            proc_wavs.append((vw, is_analyst))

        # Splice segments tightly (45ms for goal->followup, 180ms for narrator->analyst banter)
        samples: list[int] = []
        pad_edge = [0] * int(22767 * 0.02)
        samples.extend(pad_edge)
        for i, (vw, is_analyst) in enumerate(proc_wavs):
            if i > 0:
                gap_sec = 0.18 if is_analyst else 0.045
                samples.extend([0] * int(22767 * gap_sec))
            with wave.open(str(vw), "rb") as wf:
                raw = wf.readframes(wf.getnframes())
                samples.extend(struct.unpack(f"<{len(raw)//2}h", raw))
        samples.extend(pad_edge)

        dry = tdp / "dry.wav"
        with wave.open(str(dry), "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(22767)
            wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))

        # Add micro press-box booth reflection + subtle authentic stadium headset mic bleed
        bed = goal_bed if mood == "goal" else amb_bed
        bed_vol = {"goal": "0.13", "hype": "0.065", "live": "0.05", "calm": "0.04"}[mood]
        fc = (
            f"[0:a]aecho=0.86:0.88:18|36:0.13|0.06[vox];"
            f"[1:a]aloop=loop=-1:size=200000,highpass=f=280,lowpass=f=3200,volume={bed_vol}[amb];"
            f"[vox][amb]amix=inputs=2:duration=first:dropout_transition=0.04:normalize=0,"
            f"alimiter=limit=0.94:level=disabled[out]"
        )
        mixed = tdp / "mixed.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(dry), "-i", str(bed), "-filter_complex", fc, "-map", "[out]", "-ac", "1", "-ar", "22767", "-sample_fmt", "s16", str(mixed)],
            check=True,
        )

        with wave.open(str(mixed), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
            msamps = list(struct.unpack(f"<{len(raw)//2}h", raw))

    # Normalize cleanly to -12.5 dB RMS with smooth soft-knee limiting (matches original EA loudness)
    rms = math.sqrt(sum(s * s for s in msamps) / max(1, len(msamps))) / 32768.0
    target_rms = 10 ** (-12.5 / 20.0)
    gain = min(2.2, target_rms / max(rms, 1e-6))
    norm = []
    for s in msamps:
        x = (s / 32768.0) * gain
        ax = abs(x)
        if ax > 0.85:
            x = math.copysign(0.85 + 0.12 * math.tanh((ax - 0.85) / 0.12), x)
        norm.append(max(-32768, min(32767, int(round(x * 32767.0)))))

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(22767)
        wf.writeframes(struct.pack(f"<{len(norm)}h", *norm))

    final_rms = math.sqrt(sum(s * s for s in norm) / max(1, len(norm))) / 32768.0
    return len(norm) / 22767.0, 20 * math.log10(max(final_rms, 1e-6))


async def generate_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(6)

    with tempfile.TemporaryDirectory() as bed_td:
        amb_bed, goal_bed = extract_stadium_beds(Path(bed_td))

        async def build_one(entry):
            idx, sym, mood, segs = entry
            out_wav = OUT_DIR / f"{idx:03d}_{sym}.wav"
            async with sem:
                with tempfile.TemporaryDirectory() as td:
                    tdp = Path(td)
                    seg_files = []
                    for si, (text, rate, pitch, is_analyst, goal_sustain) in enumerate(segs):
                        mp3_p = tdp / f"s{si}.mp3"
                        for attempt in range(3):
                            try:
                                await synth_segment(text, rate, pitch, mp3_p)
                                break
                            except Exception:
                                if attempt == 2:
                                    raise
                                await asyncio.sleep(1.5)
                        seg_files.append((mp3_p, is_analyst, goal_sustain))
                    dur, rms_db = postprocess_broadcast(seg_files, mood, amb_bed, goal_bed, out_wav)
                    return idx, sym, dur, rms_db

        print(f"[gen_es] Generating {len(SPANISH_SCRIPTS)} high-energy Spain Spanish broadcast clips -> {OUT_DIR} ...")
        results = await asyncio.gather(*(build_one(e) for e in SPANISH_SCRIPTS))
        results.sort(key=lambda x: x[0])
        total_dur = sum(r[2] for r in results)
        print(f"[gen_es] Done! Generated {len(results)}/55 broadcast clips (total duration: {total_dur:.1f}s)")
        for idx, sym, dur, rms_db in [results[14], results[15], results[21], results[23], results[26], results[44]]:
            print(f"  {idx:3d} {sym:38s} | {dur:5.2f}s | {rms_db:5.1f} dB RMS")


if __name__ == "__main__":
    asyncio.run(generate_all())
