"""THE OWNER'S OWN VOICE for the opening and the goodbye (owner, 2 Dec 2026: "amar voice jeta deoa ache setake voice
same rekhe bivinno kotha add korar bebostha korun ... suru r ses e seta jeno amar voice ei hoi" - confirmed the same
evening: "Haa, banan").

How: the bot's opening line and its goodbye are spoken by the bot's normal voice system exactly as before (nothing in
the voice generation changes). THEN only those lines are given the colour of the OWNER's voice by OpenVoice V2's tone
colour converter (MIT licence, free, runs on the CPU): his voice print is taken from HIS OWN Telegram voice clips
(assets/owner_voice - only his own chat's clips, nobody else's voice), the line keeps its words, its timing and its
feeling, and sounds like him.

  * OWNER_CLONE=1 (repo variable) switches it on for the videos; until then it is off. mode = clone_test makes two
    sample lines in his voice and sends them to him on Telegram (nothing is posted), so he can hear it first.
  * If anything is missing (the package, the model, his clips) or a converted line looks wrong (silent, cut, a
    different length), the line stays in the bot's own voice - a video never fails because of this.
  * The model (about 130 MB) comes from the official OpenVoiceV2 page on Hugging Face once and is cached by the
    workflow (~/.cache/sks_openvoice). His voice print is kept only in that cache - never in the repository."""
import hashlib
import os
import subprocess

HF = "https://huggingface.co/myshell-ai/OpenVoiceV2/resolve/main/converter/"
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "sks_openvoice")
_M = {}


def on():
    return os.environ.get("OWNER_CLONE") == "1" and os.environ.get("MOCK") != "1"


def _download():
    os.makedirs(CACHE, exist_ok=True)
    import requests
    for name, least in (("config.json", 200), ("checkpoint.pth", 50_000_000)):
        p = os.path.join(CACHE, name)
        if os.path.exists(p) and os.path.getsize(p) >= least:
            continue
        r = requests.get(HF + name, timeout=300)
        if r.status_code != 200 or len(r.content) < least:
            raise RuntimeError(f"the voice model file {name} could not be fetched (HTTP {r.status_code})")
        with open(p + ".tmp", "wb") as f:
            f.write(r.content)
        os.replace(p + ".tmp", p)
    return os.path.join(CACHE, "config.json"), os.path.join(CACHE, "checkpoint.pth")


def _model():
    if "m" in _M:
        return _M["m"]
    import torch
    from openvoice import utils
    from openvoice.models import SynthesizerTrn
    cfg, ckpt = _download()
    hps = utils.get_hparams_from_file(cfg)
    model = SynthesizerTrn(len(getattr(hps, "symbols", [])), hps.data.filter_length // 2 + 1,
                           n_speakers=hps.data.n_speakers, **hps.model)
    sd = torch.load(ckpt, map_location="cpu")
    missing, _unexpected = model.load_state_dict(sd["model"], strict=False)
    if len(missing) > 20:                                    # (the wrong model: do not pretend)
        raise RuntimeError(f"the voice model does not fit ({len(missing)} parts missing)")
    model.eval()
    torch.set_num_threads(max(1, min(4, os.cpu_count() or 2)))
    _M["m"] = (model, hps)
    return _M["m"]


def _spec(path, hps):
    import librosa
    import torch
    from openvoice.mel_processing import spectrogram_torch
    audio, _sr = librosa.load(path, sr=hps.data.sampling_rate)
    y = torch.FloatTensor(audio).unsqueeze(0)
    return spectrogram_torch(y, hps.data.filter_length, hps.data.sampling_rate, hps.data.hop_length,
                             hps.data.win_length, center=False), len(audio)


def _se(paths):
    """the voice print (tone colour) of some recordings"""
    import torch
    model, hps = _model()
    gs = []
    with torch.no_grad():
        for p in paths:
            spec, _n = _spec(p, hps)
            gs.append(model.ref_enc(spec.transpose(1, 2)).unsqueeze(-1))
    return torch.stack(gs).mean(0)


def _clean(src, out, sr=22050):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
                    "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,"
                    "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,"
                    "highpass=f=70,loudnorm=I=-18:TP=-2", "-ar", str(sr), "-ac", "1", out], check=True, timeout=120)
    return out


def owner_print(clips, log=print):
    """his voice print from his own clips (cached by the clips' names) - or None"""
    clips = [c for c in clips if c and os.path.exists(c) and os.path.getsize(c) > 2000]
    if not clips:
        return None
    import torch
    key = hashlib.sha1("|".join(sorted(os.path.basename(c) for c in clips)).encode()).hexdigest()[:12]
    sp = os.path.join(CACHE, f"owner_{key}.pt")
    if os.path.exists(sp):
        return torch.load(sp, map_location="cpu")
    os.makedirs(CACHE, exist_ok=True)
    wavs = [_clean(c, os.path.join(CACHE, f"ref_{k}.wav")) for k, c in enumerate(clips)]
    se = _se(wavs)
    torch.save(se, sp)
    for w in wavs:
        try:
            os.remove(w)
        except OSError:
            pass
    log(f"  your voice print made from {len(clips)} of your own clips")
    return se


def convert_file(path, clips, sr_out, log=print, tau=0.3):
    """give the line at `path` (a wav) the owner's voice, in place. True when it was done and looks right."""
    try:
        import numpy as np
        import soundfile as sf
        import torch
        tgt = owner_print(clips, log)
        if tgt is None:
            log("  your voice: none of your clips could be read - the line stays in the bot's voice")
            return False
        model, hps = _model()
        src22 = _clean(path, path.replace(".wav", "_ov_in.wav"), hps.data.sampling_rate)
        src_se = _se([src22])
        spec, n_in = _spec(src22, hps)
        with torch.no_grad():
            audio = model.voice_conversion(spec, torch.LongTensor([spec.size(-1)]), sid_src=src_se, sid_tgt=tgt,
                                           tau=tau)[0][0, 0].data.cpu().float().numpy()
        if not len(audio) or float(np.abs(audio).max()) < 0.01 or abs(len(audio) - n_in) > 0.08 * n_in + 2000:
            log("  your voice: the converted line looked wrong - kept the bot's voice")
            return False
        mid = path.replace(".wav", "_ov_out.wav")
        sf.write(mid, audio / max(1e-6, float(np.abs(audio).max())) * 0.9, hps.data.sampling_rate)
        tmp = path.replace(".wav", "_ov.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mid, "-af", "loudnorm=I=-18:TP=-2", "-ar", str(sr_out),
                        "-ac", "1", tmp], check=True, timeout=120)
        try:                                                 # how close it came to his voice (for the log)
            sim = float(torch.nn.functional.cosine_similarity(_se([mid]).flatten(), tgt.flatten(), dim=0))
            log(f"  your voice: line converted (closeness to your voice print {sim:.2f})")
        except Exception:
            pass
        os.replace(tmp, path)
        for f in (src22, mid):
            try:
                os.remove(f)
            except OSError:
                pass
        return True
    except Exception as e:
        log("  your voice: skipped -", str(e)[:160])
        return False
