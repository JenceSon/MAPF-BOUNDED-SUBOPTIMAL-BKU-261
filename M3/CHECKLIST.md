# Checklist M3: Cải tiến CBS

**Phiên bản:** 1.2.0
**Ngày cập nhật:** 2026-12-21
**Tác giả:** M3, nhóm Topic 9

Phạm vi: MDD, prioritized conflicts, DG heuristic, bypass. Ngôn ngữ: Python 3.10+.

## Mục lục

- [Lịch sử thay đổi](#lịch-sử-thay-đổi)
- [A. Giao diện M3 cần](#a-giao-diện-m3-cần)
- [B. Cài đặt](#b-cài-đặt)
  - [B.1. MDD](#b1-mdd)
  - [B.2. Prioritized conflicts](#b2-prioritized-conflicts)
  - [B.3. Bypass](#b3-bypass)
  - [B.4. DG heuristic](#b4-dg-heuristic)
- [C. Tích hợp và ablation](#c-tích-hợp-và-ablation)
- [D. Lý thuyết](#d-lý-thuyết)
  - [D.1. Kiến thức nền](#d1-kiến-thức-nền)
  - [D.2. MDD](#d2-mdd)
  - [D.3. Prioritized conflicts](#d3-prioritized-conflicts)
  - [D.4. Bypass](#d4-bypass)
  - [D.5. DG heuristic](#d5-dg-heuristic)
  - [D.6. Symmetry reasoning](#d6-symmetry-reasoning)
  - [D.7. Đối chiếu 6 điểm bắt buộc](#d7-đối-chiếu-6-điểm-bắt-buộc)
- [E. Báo cáo và video](#e-báo-cáo-và-video)
- [F. Làm thêm nếu còn thời gian](#f-làm-thêm-nếu-còn-thời-gian)
- [G. Tài liệu cần đọc](#g-tài-liệu-cần-đọc)

## Lịch sử thay đổi

| Version | Date | Author | Description |
|---|---|---|---|
| v1.0.0 | 2026-12-21 | M3 | Bản đầu tiên |
| v1.1.0 | 2026-12-21 | M3 | Tách phần lý thuyết thành mục riêng |
| v1.2.0 | 2026-12-21 | M3 | Chỉ giữ việc của M3 và các điểm ghép nối với M1, M4 |

## A. Giao diện M3 cần

Các giả định để code M3 ghép được vào CBS của M1. Xác nhận với M1 trước khi tích hợp (phần C).

- [ ] Quy ước thời gian: `path[t]` là vị trí tại thời điểm `t`; edge constraint tại `t` cấm đi `u → v` từ `t` sang `t+1`.
- [ ] Quy ước chi phí: thời điểm agent đến đích và không rời đi nữa. Sum-of-costs là tổng trên mọi agent.
- [ ] Hook truy cập được `grid`, `starts`, `goals`, vì chỉ `paths`, `constraints`, `cost` thì không đủ để dựng MDD.
- [ ] `CTNode` lưu sẵn danh sách conflict, để ba hook không phải tính lại.
- [ ] Ngữ nghĩa của `bypass(node, child)`: trả về `True` nghĩa là `node` nhận path của `child`, không thêm constraint và không tách nhánh.
- [ ] Open list sắp theo `f = cost + h`; xác định `heuristic` được gọi khi sinh node hay khi lấy node ra.
- [ ] Mỗi cải tiến có cờ bật/tắt riêng, để chạy ablation.
- [ ] Tự viết `CTNode` giả và vài bản đồ nhỏ, để code và test M3 độc lập.

## B. Cài đặt

Thứ tự B.1 → B.4. Mỗi mục là một branch và một pull request, commit bằng tài khoản của mình.

### B.1. MDD

File: `mdd.py`. Ba phần sau đều dựa vào MDD.

- [ ] Dựng MDD của một agent với chi phí `c`: BFS xuôi từ start, rồi loại ngược các node không đến được đích đúng thời điểm `c`.
- [ ] Tuân thủ vertex và edge constraint của node CT hiện tại.
- [ ] Lưu cả node theo tầng và cạnh giữa hai tầng (cần cho edge conflict và joint MDD).
- [ ] Xử lý `t > c`: agent đứng yên ở đích, coi như tầng chỉ có một node.
- [ ] Cache theo khóa `(agent, c, tập constraint của agent)`.
- [ ] Test: so với liệt kê vét cạn mọi đường đi có chi phí `c` trên lưới nhỏ, có và không có constraint.

### B.2. Prioritized conflicts

File: `conflict_selection.py`

- [ ] Phân loại vertex conflict theo độ rộng tầng `t` của hai MDD: cả hai bằng 1 là cardinal, một bằng 1 là semi-cardinal, còn lại là non-cardinal.
- [ ] Phân loại edge conflict tương tự, theo số cạnh giữa tầng `t` và `t+1`.
- [ ] `choose_conflict`: ưu tiên cardinal → semi-cardinal → non-cardinal; có quy tắc phân xử cố định khi bằng nhau để kết quả tái lập được.
- [ ] Test: mỗi loại ít nhất một ví dụ dựng tay, cộng trường hợp một agent đã đứng ở đích.

### B.3. Bypass

File: `bypass.py`

- [ ] Chấp nhận `child` khi chi phí bằng `node` và số conflict giảm hẳn (điều kiện giảm hẳn bảo đảm vòng lặp dừng).
- [ ] Không thử với cardinal conflict, vì cả hai nhánh con chắc chắn tăng chi phí.
- [ ] Test: một ca được bypass, một ca bị từ chối do chi phí tăng, một ca bị từ chối do số conflict không giảm.

### B.4. DG heuristic

File: `heuristic.py`

- [ ] Chỉ xét các cặp agent đang có conflict; cặp không có conflict thì chắc chắn không phụ thuộc.
- [ ] Cặp có cardinal conflict: thêm cạnh ngay, không cần joint MDD.
- [ ] Cặp còn lại: duyệt joint MDD, nếu không có cặp đường đi nào tránh được nhau thì thêm cạnh.
- [ ] Hai MDD khác độ dài: kéo dài MDD ngắn hơn bằng cách đứng yên ở đích.
- [ ] `h` là kích thước minimum vertex cover của đồ thị, giải chính xác theo từng thành phần liên thông.
- [ ] Cache kết quả phụ thuộc của từng cặp.
- [ ] Test vertex cover: so với vét cạn trên đồ thị ngẫu nhiên nhỏ, seed cố định.
- [ ] Test admissible: `cost(root) + h(root) ≤ chi phí tối ưu` trên instance nhỏ.
- [ ] Test rectangle conflict: hai agent cắt nhau ở vùng trống, không có cardinal conflict nhưng DG vẫn cho `h = 1`.

## C. Tích hợp và ablation

- [ ] Ghép ba hook vào CBS của M1.
- [ ] **Test quan trọng nhất:** với mọi tổ hợp bật/tắt cải tiến, sum-of-costs phải giống hệt CBS gốc trên các instance nhỏ ngẫu nhiên. Lệch là có bug.
- [ ] Ghi lại số liệu của các cải tiến: số node CT sinh ra và mở rộng, thời gian dựng MDD, thời gian tính `h`, số lần bypass.
- [ ] Các cấu hình ablation, khớp với bộ chạy thực nghiệm của M4: CBS, CBS+PC, CBS+BP, CBS+DG, CBS+PC+BP+DG.
- [ ] Profile bằng `cProfile`, tối ưu phần chậm nhất.
- [ ] Kiểm tra cải tiến có lợi về runtime, không chỉ giảm số node. Nếu không lợi thì ghi nhận và giải thích trong báo cáo.

## D. Lý thuyết

Nên làm song song với phần B: học và chứng minh cải tiến nào thì cài cải tiến đó.

### D.1. Kiến thức nền

Chỉ cần hiểu, không phải viết vào báo cáo phần M3. Mọi chứng minh bên dưới đều dựa vào nó.

- [ ] Định nghĩa MAPF, vertex conflict, edge conflict, sum-of-costs.
- [ ] Vì sao CBS đúng: khi tách một conflict, mọi lời giải hợp lệ của node cha vẫn nằm trong ít nhất một node con.
- [ ] Vì sao CBS tối ưu: chi phí của node CT là cận dưới cho mọi lời giải trong cây con của nó.
- [ ] Vì sao CBS chậm: phải mở rộng mọi node có chi phí nhỏ hơn tối ưu, và cây ràng buộc có thể lớn theo hàm mũ. Mỗi cải tiến của M3 giảm kích thước cây này theo cách nào.

### D.2. MDD

- [ ] Định nghĩa hình thức và mã giả.
- [ ] Chứng minh: MDD chi phí `c` chứa đúng tất cả các đường đi có chi phí `c` thỏa constraint, không thừa không thiếu.
- [ ] Độ phức tạp thời gian và bộ nhớ: `O(c · (|V| + |E|))`.

### D.3. Prioritized conflicts

- [ ] Định nghĩa cardinal, semi-cardinal, non-cardinal qua độ rộng tầng của MDD.
- [ ] Chứng minh: tách cardinal conflict thì cả hai node con đều tăng chi phí ít nhất 1.
- [ ] Chứng minh: chọn conflict nào để tách cũng không làm mất tính complete và optimal.
- [ ] Giải thích vì sao tách cardinal trước làm cây nhỏ hơn.

### D.4. Bypass

- [ ] Mã giả và điều kiện chấp nhận.
- [ ] Chứng minh tính đúng: path mới vẫn thỏa constraint của node, chi phí không đổi, tập constraint không đổi nên không mất lời giải nào.
- [ ] Chứng minh vòng lặp dừng: số conflict là số nguyên không âm và giảm hẳn sau mỗi lần bypass.

### D.5. DG heuristic

- [ ] Định nghĩa hai agent phụ thuộc và dependency graph.
- [ ] Chứng minh admissible: trong mọi lời giải thuộc cây con, tập agent bị tăng chi phí là một vertex cover, nên tổng mức tăng ít nhất bằng minimum vertex cover.
- [ ] Giải thích vì sao CBS vẫn tối ưu khi sắp open list theo `f = cost + h` với `h` admissible.
- [ ] Độ phức tạp joint MDD: tối đa `O(c · |V|²)` cặp trạng thái, mỗi cặp có số bước chuyển là hằng số trên lưới 4 hướng.
- [ ] Minimum vertex cover là NP-hard; giải thích vì sao vẫn giải chính xác được ở đây (đồ thị nhỏ, thưa, tách theo thành phần liên thông).
- [ ] So sánh với heuristic chỉ dùng cardinal conflict: DG luôn cho `h` lớn hơn hoặc bằng.

### D.6. Symmetry reasoning

Đề bài yêu cầu phân tích phần này. Chỉ cần lý thuyết, cài đặt là tùy chọn (phần F).

- [ ] Rectangle, corridor và target symmetry: mỗi loại một hình minh họa.
- [ ] Vì sao symmetry làm cây ràng buộc tăng theo hàm mũ.
- [ ] Ý tưởng constraint phá symmetry và vì sao không làm mất lời giải tối ưu.

### D.7. Đối chiếu 6 điểm bắt buộc

Mục 3.2 của đề yêu cầu báo cáo trả lời đủ 6 điểm. Phần M3 góp vào:

| Điểm | Đóng góp của M3 |
|---|---|
| 1. Định nghĩa, độ khó | Định nghĩa MDD, cardinal conflict, dependency graph; độ khó của minimum vertex cover |
| 2. Tính đúng | Các chứng minh ở D.2 đến D.5 |
| 3. Độ phức tạp | MDD, joint MDD, minimum vertex cover |
| 4. Kiểm chứng thực nghiệm | Thời gian dựng MDD và tính `h` theo kích thước bài toán, so với lý thuyết; profiling |
| 5. Thiết kế và ablation | Đóng góp chính: bật/tắt từng cải tiến |
| 6. Optimality gap | Mọi cấu hình đều tối ưu nên gap bằng 0; đo thêm `h(root)` so với khoảng cách thật đến chi phí tối ưu |

## E. Báo cáo và video

Báo cáo, phần Extensions:

- [ ] Đưa nội dung phần D vào báo cáo, mỗi cải tiến theo cùng bố cục: vấn đề, ý tưởng, mã giả, ví dụ, chứng minh, độ phức tạp.
- [ ] Vẽ hình cho ví dụ: một MDD, một cardinal conflict, một dependency graph.
- [ ] Bàn luận kết quả ablation, kèm kiểm định Wilcoxon khi kết luận cải tiến nào tốt hơn.
- [ ] Ghi nguồn paper, khai báo phần có dùng AI.

Video, 5 phút (đề yêu cầu tối thiểu 4 phút mỗi người):

- [ ] Mỗi cải tiến: vấn đề của CBS gốc, ý tưởng, ví dụ nhỏ.
- [ ] Một biểu đồ ablation.
- [ ] Hiện tên người trình bày trên màn hình.
- [ ] Tự giải thích được toàn bộ code và chứng minh của mình.

## F. Làm thêm nếu còn thời gian

Chỉ bắt đầu khi phần C đã xong.

- [ ] WDG heuristic: gán trọng số cho cạnh bằng mức tăng chi phí tối thiểu của cặp agent. Đề bài nêu đích danh hướng này và nó dùng lại phần lớn code của DG, nên ưu tiên trước.
- [ ] Cài rectangle symmetry reasoning.

## G. Tài liệu cần đọc

Đối chiếu lại tên và năm trước khi đưa vào báo cáo.

- [ ] Sharon et al., AIJ 2015: CBS gốc.
- [ ] Sharon et al., AIJ 2013 (Increasing Cost Tree Search): MDD.
- [ ] Boyarski et al., IJCAI 2015 (ICBS): prioritized conflicts.
- [ ] Boyarski et al., ICAPS 2015 (Don't Split, Try To Work It Out): bypass.
- [ ] Felner et al., ICAPS 2018: heuristic cho CBS từ cardinal conflict.
- [ ] Li et al., IJCAI 2019 (Improved Heuristics for MAPF with CBS): DG và WDG.
- [ ] Li et al., AIJ 2021 (Pairwise Symmetry Reasoning for MAPF Search): rectangle, corridor, target symmetry.
