"""Generate neutral Spanish voiceover using ElevenLabs (Cdcespon voice) and assemble Starship_Sim_Promo.mp4."""

import os
import subprocess
from dotenv import load_dotenv
from elevenlabs import ElevenLabs, VoiceSettings

# Load ELEVENLABS_API_KEY from .env before initializing the SDK
ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(ENV_PATH, override=True)

VOICE_ID = "zf7CqLr51a3tk0HgnoyI"  # Cdcespon (cloned)
MODEL_ID = "eleven_v4"
LANGUAGE_CODE = "es"
VOICE_LEAD_IN = 0.25

SCRATCH = r"C:\Users\ccespon\.gemini\antigravity\brain\2ff86653-1b3d-4f1b-8f52-942ffa247e83\scratch"
AUDIO_EL_DIR = os.path.join(SCRATCH, "audio_elevenlabs")
CLIPS_DIR = os.path.join(SCRATCH, "clips")
MUSIC_PATH = os.path.join(SCRATCH, "audio", "soundtrack.wav")
OUT_MP4 = r"c:\Development\Antigravity\Simuladores\Starship_Sim_Promo.mp4"

SCENES = [
    (
        "01_liftoff",
        "¿Te imaginas controlar un vuelo completo de Starship desde tu navegador? Bienvenidos a nuestra serie de simuladores interactivos en 3D.",
    ),
    (
        "02_hotstage",
        "Recorre cada fase de la misión con físicas realistas, treinta y ocho cámaras en vivo y telemetría en tiempo real.",
    ),
    (
        "02b_mouse_camera",
        "A diferencia de una transmisión en vivo tradicional donde solo ves un ángulo fijo, aquí puedes arrastrar con el mouse para orbitar libremente y usar la rueda para acercar o alejar la cámara en cualquier momento.",
    ),
    (
        "03_booster_catch",
        "Sigue el descenso del propulsor Super Heavy hasta el momento exacto en que la torre lo atrapa en el aire.",
    ),
    (
        "04_orbit_sats",
        "En órbita, abre la compuerta de carga y observa el despliegue de veintiséis satélites con la Tierra de fondo.",
    ),
    (
        "05_reentry",
        "Atraviesa la atmósfera rodeado de plasma hipersónico, controlando los alerones y las cámaras libres desde cualquier ángulo.",
    ),
    (
        "06_ship_catch",
        "Y completa la misión con la maniobra de giro vertical y la captura final de la nave en la torre B.",
    ),
    (
        "07_outro_cta",
        "Esto es solo el comienzo de la serie. Tienes el link del simulador en el primer comentario. Si te gustó, dale like, suscríbete al canal y activa la campanita para no perderte el próximo.",
    ),
]


def ffprobe_duration(path: str) -> float:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


def run_ffmpeg(cmd: list[str]) -> None:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg failed:\n{res.stderr}")


def generate_voiceovers() -> None:
    os.makedirs(AUDIO_EL_DIR, exist_ok=True)
    client = ElevenLabs(api_key=os.environ.get("ELEVENLABS_API_KEY"))
    settings = VoiceSettings(
        stability=0.65,
        similarity_boost=0.82,
    )

    for idx, (sid, text) in enumerate(SCENES):
        out_mp3 = os.path.join(AUDIO_EL_DIR, f"{sid}.mp3")
        prev_text = SCENES[idx - 1][1] if idx > 0 else None
        next_text = SCENES[idx + 1][1] if idx + 1 < len(SCENES) else None

        kwargs = {
            "text": text,
            "voice_id": VOICE_ID,
            "model_id": MODEL_ID,
            "language_code": LANGUAGE_CODE,
            "voice_settings": settings,
            "output_format": "mp3_44100_128",
        }
        if prev_text:
            kwargs["previous_text"] = prev_text
        if next_text:
            kwargs["next_text"] = next_text

        print(f"Generating ElevenLabs TTS ({VOICE_ID}) for {sid}...", flush=True)
        audio = client.text_to_speech.convert(**kwargs)
        with open(out_mp3, "wb") as f:
            for chunk in audio:
                f.write(chunk)


def assemble_video() -> None:
    scene_starts = []
    cur = 0.0
    print("=== ElevenLabs Voice vs Video Clip Durations ===", flush=True)
    for sid, _ in SCENES:
        clip_path = os.path.join(CLIPS_DIR, f"{sid}.mp4")
        mp3_path = os.path.join(AUDIO_EL_DIR, f"{sid}.mp3")
        c_dur = ffprobe_duration(clip_path)
        v_dur = ffprobe_duration(mp3_path)
        margin = c_dur - (v_dur + VOICE_LEAD_IN)
        print(f"  {sid}: voice={v_dur:.2f}s | clip={c_dur:.2f}s | margin={margin:+.2f}s", flush=True)
        scene_starts.append((sid, cur, c_dur, v_dur))
        cur += c_dur

    total_dur = cur
    concat_txt = os.path.join(SCRATCH, "concat_video.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for sid, _ in SCENES:
            p = os.path.join(CLIPS_DIR, f"{sid}.mp4").replace("\\", "/")
            f.write(f"file '{p}'\n")

    merged_video = os.path.join(SCRATCH, "merged_video.mp4")
    run_ffmpeg(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-c", "copy", merged_video])

    voice_inputs = []
    filter_parts = []
    mix_labels = []
    for i, (sid, st, c_dur, v_dur) in enumerate(scene_starts):
        voice_inputs.extend(["-i", os.path.join(AUDIO_EL_DIR, f"{sid}.mp3")])
        delay_ms = int(round((st + VOICE_LEAD_IN) * 1000))
        max_v = c_dur - VOICE_LEAD_IN - 0.15
        tempo_str = ""
        if v_dur > max_v and max_v > 1.0:
            ratio = min(1.15, v_dur / max_v)
            tempo_str = f"atempo={ratio:.3f},"
        filter_parts.append(
            f"[{i}:a]{tempo_str}aresample=48000,aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms}[v{i}]"
        )
        mix_labels.append(f"[v{i}]")

    voice_filter = (
        ";".join(filter_parts)
        + f";{''.join(mix_labels)}amix=inputs={len(SCENES)}:duration=longest:normalize=0,apad=whole_dur={total_dur:.2f}[vout]"
    )
    voice_track = os.path.join(SCRATCH, "voice_track_elevenlabs.wav")
    run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            *voice_inputs,
            "-filter_complex",
            voice_filter,
            "-map",
            "[vout]",
            "-t",
            f"{total_dur:.2f}",
            "-c:a",
            "pcm_s16le",
            voice_track,
        ]
    )

    fade_out_start = max(0.0, total_dur - 2.8)
    audio_fc = (
        f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume=1.40,asplit=2[vo_main][vo_sc];"
        f"[2:a]aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.2f},aresample=48000,aformat=channel_layouts=stereo,"
        f"volume=0.20,afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_start:.2f}:d=2.8[mus];"
        f"[mus][vo_sc]sidechaincompress=threshold=0.03:ratio=4:attack=80:release=450[mus_duck];"
        f"[vo_main][mus_duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
    )

    run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-i",
            merged_video,
            "-i",
            voice_track,
            "-i",
            MUSIC_PATH,
            "-filter_complex",
            audio_fc,
            "-map",
            "0:v:0",
            "-map",
            "[aout]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            "-shortest",
            OUT_MP4,
        ]
    )
    size_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
    print(f"\nSUCCESS! Final video with Cdcespon voice: {OUT_MP4} ({size_mb:.2f} MB, {total_dur:.2f}s)", flush=True)


if __name__ == "__main__":
    generate_voiceovers()
    assemble_video()
