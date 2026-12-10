"""Penilaian manusia untuk uji komentar LLM pada daftar ide (80 komentar).

    python scripts/penilaian_komentar.py buat    -> data/eval/penilaian_komentar.html + kunci_penilaian_komentar.csv
    python scripts/penilaian_komentar.py hasil   -> baca data/eval/hasil_penilaian_komentar.csv (ekspor dari halaman)

Halaman tidak memuat nama model, waktu jawab, maupun putusan AI. Urutan diacak dengan seed tetap.
Kriteria ditetapkan sebelum menilai (sama dengan Lampiran laporan).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

EVAL = Path(__file__).resolve().parents[1] / "data" / "eval"
DATA = EVAL / "uji_komentar_daftar.csv"
KUNCI = EVAL / "kunci_penilaian_komentar.csv"
HTML = EVAL / "penilaian_komentar.html"
HASIL = EVAL / "hasil_penilaian_komentar.csv"
PILIHAN = ["keliru", "meragukan", "tidak keliru"]


def buat():
    d = pd.read_csv(DATA)
    urut = np.random.default_rng(2026).permutation(len(d))
    d = d.iloc[urut].reset_index(drop=True)
    d["kode"] = [f"K{i + 1:02d}" for i in range(len(d))]
    d[["kode", "no", "model", "cara", "putusan"]].to_csv(KUNCI, index=False)
    item = [{"kode": r.kode, "tanya": r.pertanyaan, "konteks": r.konteks, "jawab": r.jawaban} for r in d.itertuples()]
    HTML.write_text(TEMPLATE.replace("__DATA__", json.dumps(item, ensure_ascii=False)), encoding="utf-8")
    print(f"{HTML.name} ({len(item)} komentar) dan {KUNCI.name} dibuat")


def hasil():
    from sklearn.metrics import cohen_kappa_score

    h = pd.read_csv(HASIL)
    m = pd.read_csv(KUNCI).merge(h, on="kode")
    kurang = len(pd.read_csv(KUNCI)) - m["nilai"].isin(PILIHAN).sum()
    if kurang:
        print(f"PERINGATAN: {kurang} komentar belum dinilai")
    m = m[m["nilai"].isin(PILIHAN)]
    print("Penilai:", ", ".join(sorted(m["penilai"].dropna().unique())))
    t = m.pivot_table(index=["model", "cara"], columns="nilai", values="kode", aggfunc="count", fill_value=0)
    print("\nPenilaian manusia (jumlah komentar per 20):\n", t.reindex(columns=PILIHAN, fill_value=0))
    sama = (m["nilai"] == m["putusan"]).mean()
    k3 = cohen_kappa_score(m["nilai"], m["putusan"])
    kb = cohen_kappa_score(m["nilai"] == "keliru", m["putusan"] == "keliru")
    print(f"\nDibanding putusan Claude: sama {sama:.0%}, kappa 3 kelas {k3:.2f}, kappa keliru vs bukan {kb:.2f}")
    print("Batas sebelum uji: paling banyak 2 keliru dari 20.")


TEMPLATE = r"""<!doctype html><html lang="id"><head><meta charset="utf-8"><title>Penilaian komentar daftar ide</title>
<style>
body{font-family:system-ui,sans-serif;max-width:860px;margin:auto;padding:16px;line-height:1.5;color:#222}
.k{border:1px solid #ccc;border-radius:8px;padding:12px 16px;margin:14px 0}.k.ok{border-color:#3a3;background:#f6fff6}
pre{white-space:pre-wrap;background:#f4f4f4;padding:8px;border-radius:6px;font-size:13px;max-height:260px;overflow:auto}
.j{background:#fffbe6;padding:8px;border-radius:6px}label{margin-right:14px;cursor:pointer}
#bar{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #ddd;z-index:1}
input[type=text]{width:100%;box-sizing:border-box;margin-top:6px;padding:4px}button{padding:6px 14px}
</style></head><body>
<div id="bar">Nama penilai: <input id="nama" style="width:180px"> &nbsp; <b id="prog"></b> &nbsp;
<button onclick="ekspor()">Unduh hasil (CSV)</button></div>
<h2>Penilaian komentar LLM pada daftar ide</h2>
<p>Setiap kotak berisi pertanyaan pengguna, <b>konteks</b> yang diberikan ke model (daftar resep dengan bahan yang
masih kurang, atau satu resep), dan <b>komentar</b> model. Nilai komentarnya saja, berdasarkan konteks:</p>
<ul>
<li><b>Keliru</b>: memuat pernyataan yang bertentangan dengan isi resep atau bahan pengguna (misalnya bilang
"bisa langsung dimasak" padahal masih ada bahan yang kurang), atau menyebut resep yang tidak ada di konteks.</li>
<li><b>Meragukan</b>: kalimatnya bisa dibaca benar atau salah.</li>
<li><b>Tidak keliru</b>: semua pernyataannya sesuai konteks.</li>
</ul>
<p>Saran yang diawali "Ini saran umum, bukan dari resep:" boleh berasal dari luar konteks dan tidak dihitung keliru,
kecuali isinya salah. Jawaban tersimpan otomatis di browser ini. Setelah semua selesai, klik <b>Unduh hasil</b>.</p>
<div id="isi"></div>
<script>
const D=__DATA__,P=["keliru","meragukan","tidak keliru"],KEY="penilaian_komentar_v1";
let LS=null;try{LS=window.localStorage;LS.getItem(KEY)}catch(e){LS=null}
let S=JSON.parse((LS&&LS.getItem(KEY))||"{}");
const esc=s=>s.replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
nama.value=S._nama||"";nama.oninput=()=>{S._nama=nama.value;simpan()};
function simpan(){if(LS)LS.setItem(KEY,JSON.stringify(S));prog.textContent=D.filter(d=>S[d.kode]).length+" / "+D.length+" dinilai";
D.forEach(d=>document.getElementById(d.kode).classList.toggle("ok",!!S[d.kode]))}
isi.innerHTML=D.map(d=>`<div class="k" id="${d.kode}"><b>${d.kode}</b> &middot; Pertanyaan: <i>${esc(d.tanya)}</i>
<details><summary>Konteks</summary><pre>${esc(d.konteks)}</pre></details>
<div class="j">${esc(d.jawab)}</div><p>${P.map(p=>`<label><input type="radio" name="${d.kode}" value="${p}"
${S[d.kode]===p?"checked":""}> ${p}</label>`).join("")}</p>
<input type="text" placeholder="catatan (opsional)" data-c="${d.kode}" value="${esc(S[d.kode+"_c"]||"")}"></div>`).join("");
document.querySelectorAll("input[type=radio]").forEach(r=>r.onchange=()=>{S[r.name]=r.value;simpan()});
document.querySelectorAll("input[data-c]").forEach(t=>t.oninput=()=>{S[t.dataset.c+"_c"]=t.value;simpan()});
function ekspor(){if(!nama.value.trim())return alert("Isi nama penilai dulu.");
const q=v=>'"'+String(v??"").replace(/"/g,'""')+'"';
const csv="kode,nilai,catatan,penilai\n"+D.map(d=>[d.kode,S[d.kode]||"",S[d.kode+"_c"]||"",nama.value].map(q).join(",")).join("\n");
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob(["﻿"+csv],{type:"text/csv"}));
a.download="hasil_penilaian_komentar.csv";a.click()}
simpan();
</script></body></html>"""

if __name__ == "__main__":
    {"buat": buat, "hasil": hasil}[sys.argv[1] if len(sys.argv) > 1 else "buat"]()
