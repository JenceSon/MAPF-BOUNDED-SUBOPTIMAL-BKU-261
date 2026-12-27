# MAPF: CBS, ECBS và EECBS

Bài tập lớn môn Giải thuật nâng cao (CO5115), chủ đề 9: tìm đường cho nhiều agent (Multi-Agent Path Finding) với lời giải tối ưu và bounded-suboptimal. Mọi thuật toán đều tự cài đặt bằng Python, chỉ dùng thư viện chuẩn.

Nhóm HTTS, lớp CH01, giảng viên PGS. TS. Lê Hồng Trang. Video thuyết trình: https://drive.google.com/file/d/1kle52fqX5ep9Tktc1Y1vSFJN2wwiOW51/view?usp=sharing

| Mã | Thành viên | MSSV |
|---|---|---|
| M1 | Huỳnh Thái Học | 2670288 |
| M2 | Lương Thế Tổng | 2670381 |
| M3 | Đổng Hoàng Sơn | 2670361 |
| M4 | Phan Lê Khánh Trình | 2670386 |

| Solver | Bảo đảm | Mã nguồn |
|---|---|---|
| CBS | Tối ưu | [M1](M1/README.md) |
| ECBS, EECBS | Chi phí không quá `w` lần tối ưu | [M2](M2/README.md) |
| CBS+PC (CBS với Prioritized Conflicts) | Tối ưu | [M3](M3/README.md) |

Dữ liệu, bộ chạy thí nghiệm, bộ kiểm tra lời giải, thống kê và hình nằm ở [M4](M4/README.md).

Mọi lệnh dưới đây chạy từ thư mục gốc của repo.

## 1. Cài đặt

Tải mã nguồn về và vào thư mục gốc của repo:

```
git clone https://github.com/JenceSon/MAPF-BOUNDED-SUBOPTIMAL-BKU-261.git
cd MAPF-BOUNDED-SUBOPTIMAL-BKU-261
```

Cần Python 3.10 trở lên. Thư viện trong `requirements.txt` chỉ dùng cho test, thống kê, vẽ hình và animation; các solver không cần.

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r M4/requirements.txt
```

## 2. Kiểm tra

```
python -m M4.download_data --check
python -m pytest M1/tests M2/tests M3/tests M4/tests -q
```

Lệnh đầu so 153 tệp dữ liệu với mã SHA-256 đã lưu, không cần mạng.

## 3. Chạy thử một instance

```
python -m M4.run_one --solver M2:solve_eecbs --arg w=1.2 --map random-32-32-20 --scen-set random --scen-id 1 --agents 40
```

Đổi `--solver` thành `M1:solve_cbs`, `M3:solve_cbs_pc` hoặc `M2:solve_ecbs` để chạy solver khác. CBS và CBS+PC không dùng `--arg w`.

Thử cả quy trình trong vài giây:

```
python -m M4.run_batch M4/configs/smoke.json
python -m M4.stats M4/results/smoke
python -m M4.plots M4/results/smoke
```

## 4. Chạy lại toàn bộ kết quả của báo cáo

**Kết quả đã có sẵn trong repo** (`M4/results/main/`), nên có thể bỏ qua bước 4.1 và tạo lại ngay bảng và hình.

### 4.1. Thí nghiệm chính

8525 lần chạy: 3 bản đồ, 775 instance, 11 cấu hình, mỗi lần tối đa 60 giây. Mất khoảng 3 giờ 30 phút trên máy 6 nhân.

`M4/results/main/` đã chứa kết quả, nên muốn chạy lại từ đầu thì ghi ra thư mục khác:

```
python -m M4.run_batch M4/configs/main.json --out M4/results/main_moi
```

Dừng bằng Ctrl-C lúc nào cũng được; chạy lại đúng lệnh đó thì thí nghiệm tiếp tục từ chỗ dừng. Ở các bước sau, thay `M4/results/main` bằng thư mục này.

Chi phí và số node tái lập được chính xác. Runtime phụ thuộc vào máy.

### 4.2. Thống kê và bảng

```
python -m M4.stats M4/results/main
python -m M4.tables M4/results/main
```

- `M4.stats` ghi `summary.csv` và `wilcoxon.csv`: success rate, runtime, kiểm định.
- `M4.tables` in số liệu của các bảng ở mục 5.2 (chi phí) đến 5.6 (log–log). Thêm `costs`, `ablation`, `weights`, `gap` hoặc `scaling` để chỉ in một phần.

### 4.3. Hình

```
python -m M4.plots M4/results/main --settings "CBS" "ECBS w=1.2" "EECBS w=1.2" --tag solvers --language vi
python -m M4.plots M4/results/main --settings "ECBS w=1.01" "ECBS w=1.05" "ECBS w=1.1" "ECBS w=1.2" "EECBS w=1.01" "EECBS w=1.05" "EECBS w=1.1" "EECBS w=1.2" --tag w --language vi
python -m M4.plots M4/results/main --settings "CBS" "CBS+PC" --tag ablation --language vi
python -m M3.ablation_figure
```

Ba lệnh đầu ghi vào `M4/results/main/figures/`. Báo cáo dùng bản sao các tệp PDF đó trong `M4/figures/`. Lệnh cuối tạo hình so số node của CBS và CBS+PC, luôn đọc từ `M4/results/main/`.

### 4.4. Profiling

```
python -m M4.profiling run      # khoảng 5 đến 10 phút, ghi M4/results/profiling/
python -m M4.profiling table    # in tỉ lệ thời gian từng phần
```

Kết quả đã có sẵn; chỉ cần lệnh thứ hai để xem số liệu của mục 5.6.

## 5. Demo

- `M3/demo/m3_demo.html`: Prioritized Conflicts từng bước. Mở bằng trình duyệt, không cần mạng.
- Animation đường đi và CBS từng bước:

```
python -m M1.animate paths --demo --out demo_paths.gif
python -m M1.animate cbs --demo --out demo_cbs.gif
```

## 6. Báo cáo

Cần TeX Live có `latexmk` và gói `vntex`.

```
latexmk -pdf main.tex
```

Hoặc dùng [Tectonic](https://tectonic-typesetting.github.io/) (XeTeX), tự tải các gói cần thiết:

```
tectonic main.tex
```

`main.tex` tự chèn các mục trong `M1/report` đến `M4/report`. Bản đã compile: [docs/HTTS_Chu_de_9_MAPF_Bao_cao.pdf](docs/HTTS_Chu_de_9_MAPF_Bao_cao.pdf).
