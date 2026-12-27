# Checklist M3: Cải tiến CBS

**Phiên bản:** 1.9.0
**Ngày cập nhật:** 2026-12-27
**Tác giả:** M3, nhóm Topic 9

Phạm vi: một cải tiến duy nhất là prioritized conflicts, với MDD làm nền (nhóm đã thống nhất). Ngôn ngữ: Python 3.10+.

## Mục lục

- [Lịch sử thay đổi](#lịch-sử-thay-đổi)
- [A. Giao diện M3 cần](#a-giao-diện-m3-cần)
- [B. Cài đặt](#b-cài-đặt)
  - [B.1. MDD](#b1-mdd)
  - [B.2. Prioritized conflicts](#b2-prioritized-conflicts)
- [C. Tích hợp và ablation](#c-tích-hợp-và-ablation)
- [D. Lý thuyết](#d-lý-thuyết)
  - [D.1. Kiến thức nền](#d1-kiến-thức-nền)
  - [D.2. MDD](#d2-mdd)
  - [D.3. Prioritized conflicts](#d3-prioritized-conflicts)
  - [D.4. Đối chiếu 6 điểm bắt buộc](#d4-đối-chiếu-6-điểm-bắt-buộc)
- [E. Báo cáo và video](#e-báo-cáo-và-video)
- [F. Tài liệu cần đọc](#f-tài-liệu-cần-đọc)

## Lịch sử thay đổi

| Version | Date | Author | Description |
|---|---|---|---|
| v1.0.0 | 2026-12-21 | M3 | Bản đầu tiên |
| v1.1.0 | 2026-12-21 | M3 | Tách phần lý thuyết thành mục riêng |
| v1.2.0 | 2026-12-21 | M3 | Chỉ giữ việc của M3 và các điểm ghép nối với M1, M4 |
| v1.3.0 | 2026-12-24 | M3 | Thu gọn còn một cải tiến là prioritized conflicts; bỏ bypass, DG heuristic và symmetry reasoning |
| v1.4.0 | 2026-12-24 | M3 | Đánh dấu phần lý thuyết đã viết xong trong báo cáo; cập nhật giao diện theo code của M2 và M4 |
| v1.5.0 | 2026-12-24 | M3 | Gộp lý thuyết về mục 4.5, bỏ mục Mở rộng, chuyển ablation vào phần Thực nghiệm |
| v1.6.0 | 2026-12-24 | M3 | Đưa độ phức tạp vào 4.5.8, bỏ phụ lục chứng minh khỏi báo cáo; thêm bài test cắt chéo |
| v1.7.0 | 2026-12-25 | M3 | Xong B.1 (MDD); cập nhật giao diện theo CBS của M1 trên nhánh `m1/cbs`; mục 4.5.2 thêm phần bỏ sớm các ô không kịp về đích |
| v1.8.0 | 2026-12-25 | M3 | Xong B.2 và ghép vào CBS của M1; thêm config ablation; còn chạy số liệu chính thức và viết mục 5.3 |
| v1.9.0 | 2026-12-27 | M3 | Xong ablation và mục 5.3 của báo cáo |

## A. Giao diện M3 cần

Các giả định để code M3 ghép được vào CBS của M1. Xác nhận với M1 trước khi tích hợp (phần C).

- [x] Quy ước thời gian: `path[t]` là vị trí tại thời điểm `t`; edge constraint tại `t` cấm đi `u → v` từ `t` sang `t+1`. Khớp với `M2/conflicts.py`.
- [x] Quy ước chi phí: thời điểm agent đến đích và không rời đi nữa. Sum-of-costs là tổng trên mọi agent. Khớp với M2 và M4.
- [x] Kiểu dữ liệu đang có ở nhánh `m2/ecbs-eecbs`: ô là `(row, col)`, `Conflict(a1, a2, loc, t)`, `Constraint(agent, loc, t)`; `loc` là một ô hoặc một cạnh `(u, v)`.
- [x] Chữ ký M4 cần: `solve(grid, starts, goals, timeout, **options) -> (paths, stats)`, `stats` có `status`, `soc`, `hl_expanded`, `hl_generated`.
- [x] CBS của M1 đã có ở nhánh `m1/cbs`. `Conflict`, `Constraint`, `find_conflicts` ở `M1/conflicts.py`, cùng quy ước với M2.
- [x] Hook truy cập được `grid`, `starts`, `goals`: qua `node.problem`; constraint của một agent qua `node.constraints_for(agent)`.
- [x] `CTNode` lưu sẵn danh sách conflict, để bước chọn conflict không phải tính lại: `node.conflicts`.
- [x] Bật/tắt prioritized conflicts để chạy ablation: truyền hoặc không truyền `choose_conflict` cho `solve_cbs`.
- [x] Vài bản đồ nhỏ dựng tay để test. Không cần `CTNode` giả nữa, test dùng thẳng `CTNode` của M1.

## B. Cài đặt

Thứ tự B.1 → B.2. Mỗi mục là một branch và một pull request, commit bằng tài khoản của mình.

### B.1. MDD

File: `mdd.py`, test: `tests/test_mdd.py`. Prioritized conflicts dựa vào MDD.

- [x] Dựng MDD của một agent với chi phí `c`: BFS xuôi từ start, rồi loại ngược các node không đến được đích đúng thời điểm `c`.
- [x] Tuân thủ vertex và edge constraint của node CT hiện tại.
- [x] Lưu cả node theo tầng và cạnh giữa hai tầng (cần cho edge conflict).
- [x] Xử lý `t > c`: agent đứng yên ở đích, coi như tầng chỉ có một node.
- [x] Cache theo khóa `(agent, c, tập constraint của agent)`.
- [x] Test: so với liệt kê vét cạn mọi đường đi có chi phí `c` trên lưới nhỏ, có và không có constraint.

### B.2. Prioritized conflicts

File: `conflict_selection.py`, test: `tests/test_conflict_selection.py`, `tests/test_cbs_pc.py`.

- [x] Phân loại vertex conflict theo độ rộng tầng `t` của hai MDD: cả hai bằng 1 là cardinal, một bằng 1 là semi-cardinal, còn lại là non-cardinal.
- [x] Phân loại edge conflict tương tự, theo số cạnh giữa tầng `t` và `t+1`.
- [x] `choose_conflict`: ưu tiên cardinal → semi-cardinal → non-cardinal; khi bằng nhau thì theo thời điểm, đỉnh trước cạnh, rồi chỉ số agent (đúng thứ tự `find_conflicts` của M2). Gặp cardinal thì dừng sớm.
- [x] Test: chạy lại ví dụ 4 agent trong báo cáo, chi phí đều là 19. Với các đường trong hình thì mở 6 và 4 node, đúng như báo cáo; với đường mà A* của M1 chọn thì mở 7 và 5 node (đã ghi vào 4.5.6).
- [x] Test: hai agent cắt chéo ở vùng k×k (Hình ở mục 4.5.9), CBS mở 2, 7, 45, 622 node và CBS+PC mở 2, 6, 32, 344 node với k = 1 đến 4; nếu code thật ra số khác vì cách phân xử khác thì cập nhật hình.
- [x] Test: mỗi loại ít nhất một ví dụ dựng tay, cộng trường hợp một agent đã đứng ở đích.

## C. Tích hợp và ablation

- [x] Ghép vào CBS của M1: `solve_cbs_pc` trong `cbs_pc.py`.
- [x] **Test quan trọng nhất:** bật hay tắt prioritized conflicts, sum-of-costs phải giống hệt CBS gốc trên các instance nhỏ ngẫu nhiên. Lệch là có bug.
- [x] Trả số liệu qua `stats`: số node CT sinh ra và mở rộng, thời gian dựng MDD, thời gian phân loại, số conflict mỗi loại đã tách.
- [x] Hai cấu hình ablation, khớp với bộ chạy thực nghiệm của M4: CBS và CBS+PC (`configs/ablation.json`).
- [x] Chạy ablation chính thức: nằm trong lần chạy chính của M4 (`M4/results/main/`).
- [x] Profile bằng `cProfile`: trên một bài warehouse 40 agent, chậm nhất là BFS tính bảng khoảng cách của M1, phần của M3 nhỏ nên chưa cần tối ưu thêm.
- [x] Kiểm tra cải tiến có lợi về runtime: có lợi trên random và warehouse, chưa rõ trên empty; mục 5.3 nêu cả một instance bị chậm đi và lý do.
- [ ] Tùy chọn: giới hạn bộ nhớ đệm MDD (trên cây lớn có lần chạy dùng tới 4119 MB).

## D. Lý thuyết

Đã viết trong báo cáo: mục 4.5 giải thích bằng ví dụ và hình (`M3/report/prioritized_conflicts.tex`). Chứng minh kiểu toán không còn trong báo cáo, giữ ở `M3/report/chung_minh_chi_tiet.tex` kèm bảng đối chiếu với mục 4.5 và cách khôi phục. Các ô ở D.1 để tự đánh dấu khi đã hiểu và giải thích lại được.

### D.1. Kiến thức nền

Chỉ cần hiểu, không phải viết vào báo cáo phần M3. Mọi chứng minh bên dưới đều dựa vào nó.

- [ ] Định nghĩa MAPF, vertex conflict, edge conflict, sum-of-costs.
- [ ] Vì sao CBS đúng: khi tách một conflict, mọi lời giải hợp lệ của node cha vẫn nằm trong ít nhất một node con.
- [ ] Vì sao CBS tối ưu: chi phí của node CT là cận dưới cho mọi lời giải trong cây con của nó.
- [ ] Vì sao CBS chậm: phải mở rộng mọi node có chi phí nhỏ hơn tối ưu, và cây ràng buộc có thể lớn theo hàm mũ. Prioritized conflicts giảm kích thước cây này theo cách nào.

### D.2. MDD

- [x] Định nghĩa hình thức và mã giả.
- [x] Chứng minh: MDD chi phí `c` chứa đúng tất cả các đường đi có chi phí `c` thỏa constraint, không thừa không thiếu.
- [x] Độ phức tạp thời gian và bộ nhớ: `O(c · (|V| + |E|))`.

### D.3. Prioritized conflicts

- [x] Định nghĩa cardinal, semi-cardinal, non-cardinal; chứng minh nhận biết được bằng độ rộng tầng của MDD.
- [x] Chứng minh: tách cardinal conflict thì cả hai node con đều tăng chi phí ít nhất 1.
- [x] Chứng minh: chọn conflict nào để tách cũng không làm mất tính complete và optimal.
- [x] Chứng minh: còn một cardinal thì không có lời giải ở chi phí của node đó, và cardinal không tự mất ở các node con cùng chi phí.
- [x] Giải thích vì sao tách cardinal trước làm cây nhỏ hơn, và khi nào quy tắc không giúp được.
- [x] Độ phức tạp của phân loại, chọn conflict và bộ nhớ đệm MDD.
- [x] Phân tích như một kỹ thuật thiết kế thuật toán (mục 4.5.10).

### D.4. Đối chiếu 6 điểm bắt buộc

Mục 3.2 của đề yêu cầu báo cáo trả lời đủ 6 điểm. Phần M3 góp vào:

| Điểm | Đóng góp của M3 |
|---|---|
| 1. Định nghĩa, độ khó | Định nghĩa MDD và ba loại conflict |
| 2. Tính đúng | Các chứng minh ở D.2 và D.3 |
| 3. Độ phức tạp | Dựng MDD, phân loại và chọn conflict |
| 4. Kiểm chứng thực nghiệm | Thời gian dựng MDD và phân loại theo kích thước bài toán, so với lý thuyết; profiling |
| 5. Thiết kế và ablation | Đóng góp chính: bật/tắt prioritized conflicts |
| 6. Optimality gap | Cả hai cấu hình đều tối ưu nên gap bằng 0 |

## E. Báo cáo và video

Báo cáo, mục 4.5 và 5.3:

- [x] Đưa nội dung phần D vào báo cáo, theo bố cục: vấn đề, ý tưởng, mã giả, ví dụ, chứng minh, độ phức tạp.
- [x] Vẽ hình cho ví dụ: một MDD, ba loại conflict, hai cây ràng buộc có và không có ưu tiên.
- [x] Viết `M3/report/ablation.tex` (mục 5.3): bàn luận kết quả, kèm kiểm định Wilcoxon.
- [x] Ghi nguồn paper.
- [ ] Điền dòng M3 trong bảng khai báo sử dụng AI (phụ lục của `main.tex`).

Video, 5 phút (đề yêu cầu tối thiểu 4 phút mỗi người):

- [ ] Prioritized conflicts: vấn đề của CBS gốc, ý tưởng, ví dụ nhỏ.
- [ ] Một biểu đồ ablation.
- [ ] Hiện tên người trình bày trên màn hình.
- [ ] Tự giải thích được toàn bộ code và chứng minh của mình.

## F. Tài liệu cần đọc

Tên, năm và số trang đã được đối chiếu khi đưa vào `references.bib`. Đánh dấu khi đã đọc.

- [ ] Sharon et al., AIJ 2015: CBS gốc.
- [ ] Sharon et al., AIJ 2013 (Increasing Cost Tree Search): MDD.
- [ ] Boyarski et al., IJCAI 2015 (ICBS): prioritized conflicts.
