# Voynich Lab — Thiết kế chương trình nghiên cứu và kiểm định giả thuyết

- **Ngày:** 2026-12-17
- **Trạng thái:** Draft for approval
- **Phạm vi:** Thu thập dữ liệu gốc Voynich Manuscript, xây workbench tái lập, chạy các kiểm định thống kê và giả thuyết có pre-registration. Không hứa giải mã toàn bộ.
- **Vị trí dự kiến:** `/data/user/0/ai.antigem/files/home/projects/voynich-lab/`

---

## 1. Mục tiêu và lý do

Người dùng muốn tự tìm hiểu và thử giải mã Voynich Manuscript (Beinecke MS 408) một cách nghiêm túc, không chỉ đọc các tuyên bố trên web. Vì đây là bài toán đã thất bại hàng trăm năm và có rất nhiều claim thiếu kiểm chứng, mục tiêu của dự án **không phải** là tạo thêm một bản dịch nghe hợp lý, mà là:

1. **Đóng băng dữ liệu gốc** (ảnh trang, bản chuyển tự, metadata, bibliography) với provenance và SHA-256.
2. **Xây workbench tái lập** để bất kỳ ai cũng chạy lại được các phân tích.
3. **Đo cái đo được**: cấu trúc thống kê, khác biệt giữa các bản chuyển tự, Currier A/B, section/hand, các đặc trưng ngôn ngữ.
4. **Kiểm định giả thuyết có pre-registration**, gồm cả null models và known-language controls.
5. **Chỉ công bố “giải mã”** nếu một candidate vượt qua được quy trình falsification và kiểm chứng độc lập.

Giá trị của dự án nằm ở **negative results trung thực** và **hạ tầng đo lường**, không phải ở một headline number.

---

## 2. Goals, non-goals, anti-goals

### Goals

- G0. Data snapshot có manifest SHA-256, ngày tải, URL, license/rights.
- G1. Parser IVTFF 2.0 cho các bản chuyển tự chính; xuất bảng phân tích chuẩn (locus, line, word, section, hand).
- G2. So sánh chéo tối thiểu 3 bản chuyển tự (ZL3b, IT2a, RF1b) và định lượng mức bất đồng.
- G3. Descriptive baseline: tần suất glyph/từ, Zipf, entropy, index of coincidence, word-length, positional constraints, Currier A/B.
- G4. Null models: shuffled text, matched unigram/bigram random, Timm–Schinner generator, Rugg-style grille, known-language controls.
- G5. Pre-register và chạy tối thiểu 6 giả thuyết ban đầu (H01–H08, tùy dữ liệu).
- G6. Báo cáo positive/negative, kèm effect size, CI, permutation test, FDR.
- G7. Repro package: `Makefile`, script, environment, hash; chạy một lệnh.
- G8. Nếu có candidate decipherment: đưa qua falsification protocol trước khi gọi là “giải mã”.

### Non-goals

- Không hứa giải mã toàn bộ Voynich trong một thời hạn cố định.
- Không dùng LLM làm oracle hoặc bằng chứng.
- Không trộn ledger này với `CLAIMS.md` của Neuralese.
- Không redistribute PDF/bài báo có bản quyền; chỉ lưu metadata/link/notes.
- Không commit ảnh thô hoặc dữ liệu lớn vào git.
- Không xây giao diện web, app, hay video trong giai đoạn này.

### Anti-goals

- Không công bố headline number thiếu artifact, split, seed/hash, caveat.
- Không chọn lọc dòng/trang đẹp để “chứng minh” một giả thuyết.
- Không dùng một bản chuyển tự duy nhất rồi coi là bằng chứng.
- Không suy ra “nghĩa” chỉ từ thống kê.
- Không dùng “80% từ khớp từ điển” như bản dịch.
- Không dùng phép loại suy (Voynich = neuralese, Voynich = AI) làm bằng chứng.
- Không tuyên bố “FBI/NSA đầu hàng” như một sự thật lịch sử.

---

## 3. Ràng buộc

### Phần cứng / phần mềm

- Android 13 aarch64, CPU-only; không có Docker, không có `tectonic`/`pdflatex`, không có `torch`.
- Python 3.14.10; NumPy 2.5.5; Pillow 13.0.0; jsonschema 4.26.0.
- Có thể dùng stdlib + NumPy + Pillow. Chỉ thêm thư viện nếu cài được và thật sự cần (ví dụ scikit-learn cho topic model); mọi dependency phải pin trong `requirements.txt`.
- Ổ đĩa còn khoảng 29 GB. Ưu tiên ảnh JPEG/PNG kích thước vừa cho phân tích; chỉ tải full-res cho trang cần kiểm tra chi tiết.

### Mạng / nguồn dữ liệu

- **Yale IIIF manifest** `https://collections.library.yale.edu/manifests/2002046` hiện trả **403** từ mạng này (đã kiểm tra 2026-12-17). Đây vẫn là nguồn metadata chuẩn; sẽ thử lại sau, ghi lại trạng thái.
- **Wikimedia Commons** có category `Category:Voynich manuscript` với 224 file, gồm `File:Voynich_Manuscript.pdf` (209 trang, ~56 MB, public domain) và các ảnh `Voynich Manuscript (N).jpg`. Dùng làm nguồn ảnh fallback/primary, ghi rõ nguồn.
- **voynich.nu** cung cấp các bản chuyển tự IVTFF 2.0:
  - `https://www.voynich.nu/data/ZL3b-n.txt` (EVA, primary)
  - `https://www.voynich.nu/data/IT2a-n.txt` (Takahashi, replication)
  - `https://www.voynich.nu/data/RF1b-er.txt` (reference, replication)
  - `https://www.voynich.nu/data/CD2a-n.txt` (Currier–D’Imperio)
  - `https://www.voynich.nu/data/GC2a-n.txt` (v101)
  - `https://www.voynich.nu/data/FG2a-n.txt` (FSG)
  - `https://www.voynich.nu/data/VT0e-n.txt` (voynichese.com)
  - `https://www.voynich.nu/data/000_README.txt` (mô tả và version)
  - `https://www.voynich.nu/software/ivtt/IVTFF_format.pdf` (định dạng)
- **Bibliography**: D’Imperio 1978; Tiltman 1967; Currier 1976; Zandbergen; Montemurro & Zanette 2013; Timm & Schinner 2019; Hauer & Kondrak 2016; Rugg 2004; các bài phê bình. Lưu metadata + link; chỉ tải PDF khi license cho phép và không commit vào repo.

### Quyền / license

- Ảnh Yale: public domain theo Yale; vẫn kiểm tra điều kiện sử dụng của Beinecke trước khi redistribute.
- Wikimedia Commons: public domain; ghi attribution và URL file.
- Bản chuyển tự voynich.nu: ghi nguồn, tác giả, version; không tự nhận là của mình.
- Bài báo: giữ link/metadata; không đưa PDF có bản quyền vào repo công khai.

---

## 4. Các hướng đã cân nhắc

### Hướng A — Data freeze + audit + pre-registered hypothesis lab (đã chọn)

Gom dữ liệu gốc, chuẩn hoá, mô tả, dựng null models, pre-register giả thuyết, kiểm định, báo cáo. Đây là hướng duy nhất vừa trả lời được “tự giải mã” vừa giữ được tiêu chuẩn khoa học.

**Điểm mạnh:** tái lập, có provenance, có thể công bố negative results, tránh overfit.
**Điểm yếu:** không hứa có bản dịch; cần kỷ luật và thời gian.

### Hướng B — Single-theory sprint

Chọn một giả thuyết (Latin shorthand, Hebrew anagram, homophonic, constructed language) rồi dồn solver. Nhanh và hấp dẫn, nhưng rủi ro overfit cực cao; dễ lặp lại lịch sử các claim thất bại. Chỉ dùng sau A hoặc khi có crib rõ ràng.

### Hướng C — AI-first

Dùng LLM/neural để sinh bản dịch/ánh xạ. Không kiểm chứng được; LLM hallucinate và đã học các claim cũ. Chỉ dùng như **hypothesis generator** bên trong A, không dùng làm bằng chứng.

**Quyết định:** A là chương trình chính; B và C là module tùy chọn trong A.

---

## 5. Kiến trúc thư mục

```
voynich-lab/
  README.md
  RIGHTS.md
  HYPOTHESES.md
  LEDGER.md
  Makefile
  requirements.txt
  data/
    manifest.json          # URL, ngày tải, SHA-256, bytes, license, notes
    raw/                   # gitignored: ảnh, transcription gốc
    processed/             # bảng TSV/JSON đã chuẩn hoá
  scripts/
    fetch.py               # tải và hash dữ liệu
    parse_ivtff.py         # parser IVTFF 2.0
    reconcile.py           # so sánh chéo transcription
    stats.py               # descriptive baseline
    nulls.py               # null models / generators
    hypotheses.py          # chạy các test đã pre-register
    report.py              # sinh báo cáo + figure
  reports/
    figures/
  docs/
    superpowers/specs/2026-12-17-voynich-lab-design.md
```

- `data/raw/` và ảnh thô nằm ngoài git; `data/manifest.json` và hash được track.
- `LEDGER.md` tách biệt hoàn toàn với `CLAIMS.md` của Neuralese.
- Mọi script chạy được từ thư mục gốc; không hard-code đường dẫn tuyệt đối.

---

## 6. Protocol theo phase

### P0 — Data freeze (ước tính 1–2 ngày)

1. Tải và lưu `manifest.json` của Yale (nếu 403, ghi lỗi + thử lại sau).
2. Tải các bản chuyển tự từ voynich.nu; lưu raw + SHA-256.
3. Tải ảnh từ Wikimedia Commons (PDF hoặc từng trang); map số trang với folio; lưu hash.
4. Ghi metadata bibliography (link, tác giả, năm, license).
5. Tạo `data/manifest.json` với tất cả URL, ngày tải, bytes, SHA-256, content-type, license, notes.
6. Đóng băng snapshot `voynich-v0` (chỉ metadata + hash; raw để ngoài git).

**Exit:** manifest đầy đủ; ít nhất 3 transcription tải được; ảnh có ít nhất một nguồn hợp lệ.

### P1 — Transcription reconciliation (1–2 ngày)

1. Parse IVTFF 2.0: locus, page, line, word, paragraph, section, hand (`$H`), Currier hand (`$C`).
2. Tạo bảng chuẩn: `page`, `folio`, `section`, `hand`, `line_id`, `word_id`, `token`, `transcription`, `flags`.
3. So sánh ZL3b vs IT2a vs RF1b:
   - token-level agreement;
   - normalized edit distance;
   - word-boundary disagreement;
   - missing/extra loci.
4. Đánh dấu token không ổn định; các test sau phải chạy trên cả primary và replication.
5. Chọn **ZL3b** làm primary; **IT2a** và **RF1b** làm replication.

**Exit:** báo cáo reconciliation + bảng processed; biết chỗ nào dữ liệu không đáng tin.

### P2 — Descriptive baseline + null models (2–3 ngày)

1. Thống kê mô tả:
   - glyph frequency, word frequency, word length;
   - Zipf slope; entropy (glyph, word, conditional);
   - index of coincidence;
   - vị trí glyph trong từ (đầu/giữa/cuối);
   - line-initial vs line-medial;
   - Currier A/B và section/hand differences.
2. Null models:
   - shuffle words across text;
   - shuffle glyphs within words;
   - random text matched unigram;
   - random text matched bigram;
   - Timm–Schinner self-citation generator;
   - Rugg-style grille generator;
   - known-language controls: Latin, Italian, German, Hebrew, Arabic (texts có license).
3. So sánh bằng effect size (Cohen’s d, KL/JS divergence), bootstrap CI, permutation test.
4. Vẽ figure; lưu bảng kết quả.

**Exit:** biết đặc trưng nào của Voynich khác null/known-language một cách ổn định; đặc trưng nào không.

### P3 — Pre-registered hypothesis tests (1–2 tuần)

1. Viết `HYPOTHESES.md` trước khi chạy: ID, giả thuyết, dự đoán, test, metric, threshold, split, decision rule, ngày, commit hash.
2. Chạy trên primary; lặp lại trên replication.
3. Dùng held-out split theo folio/page, stratified theo section/hand.
4. Correction multiple comparisons (Benjamini–Hochberg), permutation test, effect size.
5. Ghi kết quả vào `LEDGER.md`: supported / rejected / inconclusive / unstable.

**Exit:** tối thiểu 6 giả thuyết được test và ghi ledger; không có claim nào thiếu artifact.

### P4 — Candidate decipherment falsification (chỉ khi có candidate)

Nếu một phương pháp sinh ra bản dịch hoặc ánh xạ glyph:

1. Dịch được phần lớn văn bản, không chỉ vài dòng.
2. Nhất quán giữa các section và Currier A/B.
3. Dự đoán được điều chưa dùng để fit: nhãn cây, zodiac, tên riêng, sự kiện.
4. Sống qua ít nhất 2 bản chuyển tự.
5. Có code/data để tái lập.
6. Được ít nhất một chuyên gia độc lập xem xét.
7. Nếu fail bất kỳ mục nào → ghi negative, không gọi là “giải mã”.

### P5 — Report + repro package (1–2 ngày)

1. `reports/final.md`: mục tiêu, dữ liệu, phương pháp, kết quả, negative results, limitations.
2. `Makefile` / `reproduce.sh`: một lệnh chạy lại từ raw → processed → report.
3. `requirements.txt`, environment, seeds, hash.
4. `RIGHTS.md`: nguồn, license, attribution.
5. Tùy chọn: public repo hoặc Note trên hub, nhưng phải tách khỏi ledger Neuralese.

---

## 7. Hypothesis registry ban đầu

| ID | Giả thuyết | Dự đoán / test | Tiêu chí quyết định |
|---|---|---|---|
| H01 | Văn bản là ngôn ngữ tự nhiên (không phải cipher/hoax) | Mạng đồng xuất hiện có modularity / long-range mutual information cao hơn null | Nếu không cao hơn null ổn định → giảm ủng hộ |
| H02 | Thay thế đơn bảng (monoalphabetic) | IC/frequency profile phù hợp với substitution | Nếu profile không khớp → reject |
| H03 | Đa bảng / homophonic | Periodicity, entropy, symbol inventory | Không có key/crib → có thể inconclusive |
| H04 | Latin/Italian viết tắt | Expansion consistency; crib-based | Nếu không nhất quán → reject |
| H05 | Ngôn ngữ nhân tạo | Phonotactic/morphological regularity so với natural/generator | Nếu giống generator hơn → nghiêng hoax/generator |
| H06 | Hoax / self-citation | Local repetition/self-citation statistics so với Timm–Schinner | Nếu khớp generator → hoax plausible, không chứng minh |
| H07 | Section/hand structure | Topic clusters khớp section/hand hơn chance | Nếu khớp → cấu trúc nội tại có thật |
| H08 | Image-text alignment | Word clusters gần hình dự đoán category/nhãn | Cần nhãn đủ mạnh; nếu không → inconclusive |

Mỗi hypothesis phải có:
- **Prediction** (trước khi xem test data).
- **Metric** và **threshold**.
- **Split** (folio/page/section/hand).
- **Decision rule** (supported/rejected/inconclusive).
- **Ngày + commit hash** khi đăng ký.

---

## 8. Thống kê và kiểm chứng

- **Splits:** hold-out 20% folio, stratified theo section/hand; pre-register trước khi chạy.
- **Metrics:** effect size (Cohen’s d, KL/JS divergence, AUC), bootstrap 95% CI, permutation test (≥10,000 lần), Benjamini–Hochberg FDR.
- **Multiple transcriptions:** kết quả phải cùng hướng/effect ở ZL3b và ít nhất một replication (IT2a hoặc RF1b); nếu không → “unstable”.
- **Null models:** tối thiểu 3; báo cáo phân bố null, không chỉ p-value.
- **Reproducibility:** seed cố định, `requirements.txt`, `Makefile`, một lệnh; không tải dữ liệu ẩn trong lúc chạy test.
- **Claim ledger:** mỗi claim có ID, status, artifact, split, hash, caveat; không có claim nào chỉ dựa trên một dòng/trang.

---

## 9. Tiêu chí thành công

**Tối thiểu (đủ để coi là thành công):**
- Data snapshot có manifest hash.
- Reconciliation giữa ≥3 bản chuyển tự.
- Descriptive baseline + null models.
- ≥6 giả thuyết pre-registered và test.
- Report + repro package.

**Mạnh:**
- Một giả thuyết được supported/rejected rõ ràng, ổn định qua transcriptions và splits.
- Một candidate decipherment vượt qua falsification (rất khó, không hứa).

**Thất bại:**
- Kết quả không ổn định; ghi negative. Đây vẫn là kết quả khoa học hợp lệ.

---

## 10. Rủi ro và cách giảm

| Rủi ro | Giảm |
|---|---|
| Underdetermination / overfitting | Pre-registration, held-out, null models, multiple transcriptions |
| Transcription errors | So sánh chéo, flag token không ổn định, báo cáo disagreement |
| Ảnh Yale 403 | Dùng Wikimedia Commons; ghi rõ nguồn; thử lại Yale sau |
| Quyền tác giả | Chỉ lưu metadata/link; kiểm tra license; `RIGHTS.md` |
| Ổ đĩa / compute | Ảnh resized; CPU-only; cache; xóa raw không cần |
| Scope creep | Phase gate; không làm UI/video trong giai đoạn này |
| Public misinterpretation | Caveat mọi báo cáo; không headline “đã giải mã” |
| LLM hallucination | LLM chỉ là hypothesis generator; không dùng làm bằng chứng |
| “Crank” risk | External review; ledger; tiêu chí falsification rõ |

---

## 11. Những gì còn để builder quyết

- Mapping chính xác giữa ảnh Wikimedia và folio Yale (cần kiểm tra thủ công một số trang).
- Chi tiết parser IVTFF (các tag, high-ascii, unreadable glyphs).
- Ngưỡng thống kê cụ thể cho từng hypothesis (sẽ chốt trong `HYPOTHESES.md` trước khi chạy).
- Có cần public repo/GitHub hay chỉ local.
- Có mời chuyên gia ngoài review không; nếu có, ai.
- Có dùng thêm scikit-learn/statsmodels không, hay chỉ NumPy/stdlib.

---

## 12. Quyết định cần duyệt

- [ ] Đồng ý Hướng A và phạm vi trong document này.
- [ ] Đồng ý vị trí `voynich-lab/` (tách khỏi hub Neuralese).
- [ ] Đồng ý rằng giai đoạn này **không** hứa giải mã toàn bộ; mục tiêu là hạ tầng + kiểm định + báo cáo trung thực.
- [ ] Sau khi duyệt, bước tiếp theo là lập implementation plan chi tiết (writing-plans), rồi mới tải dữ liệu và viết code.

---

*Design doc này là draft; reviewer độc lập sẽ đọc trước khi trình duyệt chính thức.*
