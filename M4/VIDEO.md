# M4: kịch bản phần video (4 phút 30)

Phần M4 kết thúc video: dữ liệu, thiết lập thí nghiệm, phương pháp đánh giá, kết quả và kết luận của cả nhóm. Hiện tên người trình bày trên màn hình suốt phần này (đề bài yêu cầu).

Kịch bản đi theo 8 slide của Phần 5 và Kết luận trong deck của nhóm; lời nói dưới đây cũng là ghi chú người nói của từng slide. Số trang là số trang trong deck sau khi chèn hai slide mới (33 và 36).

Mọi con số là số cuối của lần chạy chính ngày 26/12/2026: 8.525 lần chạy, 6.346 giải được, 481 hết giờ, 1.698 bị bỏ qua, không có lỗi và không có lời giải sai.

## Dàn ý

| Thời lượng | Slide | Nội dung | Hiện trên màn hình |
|---|---|---|---|
| 0:00 – 0:10 | 31 | **Trang mở Phần 5** | Tên người trình bày |
| 0:10 – 0:55 | 32 | **Thiết lập: 3 bản đồ, 11 cấu hình, 8.525 lần chạy** | Bốn dòng thiết lập, hình ba bản đồ |
| 0:55 – 1:30 | 33 | **Phương pháp: mọi lời giải đều được kiểm tra lại** | Ba thẻ kiểm tra, dải thống kê |
| 1:30 – 2:10 | 34 | **Success rate** | Hình `slide_solvers_success_rate` |
| 2:10 – 2:50 | 35 | **Runtime và số node** | Hình `slide_solvers_runtime`, ba số lớn |
| 2:50 – 3:40 | 36 | **Ảnh hưởng của w và khoảng cách tới tối ưu** | Hình `slide_w_by_w`, ba số lớn |
| 3:40 – 4:25 | 37 | **Kết luận và hạn chế** | Ba thẻ kết quả, dải hạn chế |
| 4:25 – 4:30 | 38 | **Hỏi đáp** | Lời cảm ơn |

Cả kịch bản dài khoảng 950 tiếng: 4 phút 30 nếu nói 210 tiếng mỗi phút, 5 phút nếu nói 190 tiếng mỗi phút. Đề bài yêu cầu mỗi người ít nhất 4 phút, và cả video không quá 25 phút.

## Lời nói

### Slide 31. Trang mở Phần 5 (0:00 – 0:10)

> Em chào thầy cô và các bạn. Em là [họ tên], phụ trách phần thực nghiệm. Phần này trả lời câu hỏi: trên dữ liệu chuẩn, các thuật toán vừa trình bày chạy ra sao.

### Slide 32. Thiết lập: 3 bản đồ, 11 cấu hình, 8.525 lần chạy (0:10 – 0:55)

> Nhóm em dùng MovingAI MAPF benchmark với ba bản đồ có cấu trúc khác nhau: một bản đồ trống 32 nhân 32, một bản đồ cùng kích thước có 20 phần trăm vật cản ngẫu nhiên, và một nhà kho 161 nhân 63 ô với các hành lang chỉ rộng một ô. Mỗi bản đồ có 25 tệp scenario, và instance có k agent là k dòng đầu của tệp, nên mỗi mức số agent có 25 instance. Số agent tăng từ 10 đến 150, mỗi lần chạy có 60 giây; khi một cấu hình không giải được một mức thì các mức lớn hơn của tệp đó được tính là thất bại. Nhóm em so sánh 11 cấu hình: CBS, CBS có Prioritized Conflicts, và ECBS, EECBS với các giá trị w từ 1 đến 1,2, tổng cộng 8.525 lần chạy. Thiết lập được chọn trên loại scenario even, còn mọi kết quả báo cáo lấy từ loại random.

### Slide 33. Phương pháp: mọi lời giải đều được kiểm tra lại (0:55 – 1:30)

> Nguyên tắc của nhóm em là không tin vào số liệu solver tự báo. Mỗi lời giải được một validator riêng diễn lại từng bước thời gian, để chắc rằng không có vertex conflict và edge conflict; validator này không dùng chung mã với solver nào. Sum-of-costs được tính lại từ các path. Với ECBS và EECBS, nhóm em kiểm tra trên từng lần chạy rằng chi phí không vượt quá w nhân cận dưới. Về thống kê, runtime được tóm tắt bằng trung vị và khoảng tứ phân vị, lần chạy thất bại tính là 60 giây. Khi nói cấu hình này nhanh hơn cấu hình kia, nhóm em dùng kiểm định Wilcoxon signed-rank trên các cặp cùng instance. Chi phí chỉ được so trên những instance mà mọi cấu hình đều giải được.

### Slide 34. Success rate (1:30 – 2:10)

> Đây là success rate theo số agent, mỗi ô là một bản đồ. Đường màu xanh là CBS. Trên bản đồ empty, ở 40 agent CBS giải được 13 trên 25 instance, ở 60 agent còn 4, và từ 80 agent thì không giải được instance nào. Trên bản đồ random, CBS dừng ở 50 agent, và trên warehouse ở 60 agent. Trong khi đó, ECBS và EECBS với w bằng 1,2 giải được cả 25 instance ở mọi mức trên cả ba bản đồ, tức toàn bộ 775 instance. Như vậy, chỉ cần chấp nhận lời giải đắt hơn tối ưu tối đa 20 phần trăm, số agent giải được tăng hơn ba lần so với mức mà CBS còn giải được quá nửa số instance.

### Slide 35. Runtime và số node (2:10 – 2:50)

> Về thời gian, hình này vẽ trung vị runtime trên trục log–log, vùng tô là khoảng tứ phân vị. Đường của CBS đi lên rất dốc và chạm giới hạn 60 giây từ 50 agent, còn ECBS với w bằng 1,2 ở 150 agent vẫn chỉ mất khoảng 1,1 giây. Lý do nằm ở số node của cây ràng buộc, đúng như phần phân tích độ phức tạp: trên bản đồ random với 30 agent, CBS mở trung bình khoảng 36.700 node, còn ECBS chỉ mở khoảng 3 node. Số node không phụ thuộc ngôn ngữ lập trình, nên chênh lệch này không phải do mã Python. Kiểm định Wilcoxon cho p nhỏ hơn 0,01 từ 20 agent trên random và từ 40 agent trên hai bản đồ còn lại.

### Slide 36. Ảnh hưởng của w và khoảng cách tới tối ưu (2:50 – 3:40)

> Hệ số w quyết định sự đánh đổi. Hàng trên của hình cho thấy tỉ lệ giải được tăng theo w. Chỉ cần cho phép kém tối ưu 1 phần trăm, ECBS đã giải được 14 trên 25 instance ở 80 agent, nơi CBS không giải được instance nào. Hàng dưới là cái giá phải trả: tỉ số giữa chi phí và cận dưới, so với đường nét đứt là cận w. Trên các instance đã biết chi phí tối ưu, lời giải với w bằng 1,2 chỉ đắt hơn tối ưu trung bình 0,6 phần trăm, dù được phép tới 20 phần trăm. Giữa ECBS và EECBS, EECBS giải được nhiều hơn khi w rất sát 1: 13 so với 7 instance ở 100 agent. Với w lớn hơn, hai thuật toán gần như trùng nhau. Điều này khớp với bài báo gốc: bản EECBS cơ bản ở đó cũng chỉ hơn ECBS trên một số bản đồ, và hơn nhiều nhất khi w nhỏ. Mức vượt trội mà bài báo nêu là của EECBS có thêm bốn cải tiến như bypass và symmetry reasoning, mà nhóm em không cài.

### Slide 37. Kết luận và hạn chế (3:40 – 4:25)

> Nhóm em có ba kết luận. Một: CBS cho lời giải tối ưu nhưng chỉ dùng được với vài chục agent. Hai: chấp nhận một sai lệch nhỏ đổi lại khả năng mở rộng lớn; với w bằng 1,2, số agent giải được tăng hơn ba lần, trong khi lời giải thực tế đắt hơn tối ưu chưa đến 1 phần trăm. Ba: trong 8.525 lần chạy, không lời giải nào bị validator bác bỏ, và mọi lời giải đều thỏa cận w, đúng như phần chứng minh. Về hạn chế: mã viết bằng Python, nên thời gian tuyệt đối không so trực tiếp được với bản C++ của tác giả. Ở mức số agent cao nhất, w bằng 1,2 vẫn giải được mọi instance, nên nhóm em chưa tìm ra giới hạn của nó. Và khoảng cách tới tối ưu chỉ đo được trên những instance mà một solver tối ưu giải kịp.

### Slide 38. Hỏi đáp (4:25 – 4:30)

> Phần trình bày của nhóm em đến đây là hết. Cảm ơn thầy cô và các bạn đã theo dõi.

## Tạo các hình

Chạy từ thư mục gốc của repo. Hình cho slide dùng nhãn tiếng Việt và chữ lớn hơn 1,5 lần:

```
python -m M4.stats M4/results/main
python -m M4.plots M4/results/main --settings "CBS" "ECBS w=1.2" "EECBS w=1.2" --tag slide_solvers --language vi --text-scale 1.5
python -m M4.plots M4/results/main --settings "ECBS w=1.01" "ECBS w=1.05" "ECBS w=1.1" "ECBS w=1.2" "EECBS w=1.01" "EECBS w=1.05" "EECBS w=1.1" "EECBS w=1.2" --tag slide_w --language vi --text-scale 1.5
```

Các hình nằm trong `M4/results/main/figures/`, mỗi hình có bản PNG và PDF. Slide dùng `slide_solvers_success_rate`, `slide_solvers_runtime` và `slide_w_by_w`.

## Các số trong lời nói lấy từ đâu

| Số | Ý nghĩa | Nguồn |
|---|---|---|
| 13/25, 4/25, 0/25 | CBS trên `empty-32-32` ở 40, 60 và 80 agent | `summary.csv`, cột `solved` |
| 50 và 60 agent | Mức đầu tiên CBS không giải được instance nào trên `random-32-32-20` và `warehouse-10-20-10-2-1` | `summary.csv` |
| 775 instance | ECBS và EECBS với `w` = 1,2 giải được mọi instance | `summary.csv` |
| hơn ba lần | Mức cao nhất (150, 120, 150 agent) chia cho mức cuối cùng CBS còn giải được quá nửa (40, 25, 30 agent) | `summary.csv` |
| 1,1 giây | Trung vị của ECBS `w` = 1,2 ở 150 agent trên `empty-32-32` | `summary.csv`, cột `time_median` |
| 36.700 và 3 node | Trung bình trên `random-32-32-20`, 30 agent, 9 instance cả ba cấu hình của hình cùng giải được | `figures/slide_solvers_summary.csv`, cột `hl_expanded_mean` |
| p < 0,01 | Wilcoxon signed-rank, CBS so với ECBS `w` = 1,2 | `wilcoxon.csv` |
| 14/25; 13 so với 7 | ECBS `w` = 1,01 ở 80 agent; EECBS và ECBS `w` = 1,01 ở 100 agent, `empty-32-32` | `summary.csv` |
| 0,6% | Trung bình SoC / tối ưu với `w` = 1,2 là 1,0057, trên 363 instance đã biết tối ưu; lớn nhất 1,029 | `runs.csv` qua `M4.stats` |

## Câu hỏi nên tự trả lời được

Đề yêu cầu mỗi người giải thích được mã nguồn và phân tích của phần mình.

- **Vì sao dùng trung vị, không dùng trung bình, cho runtime?** Runtime bị chặn ở 60 giây và lệch mạnh. Với lần chạy hết giờ ta chỉ biết thời gian thật ít nhất là 60 giây, nên trung bình không có nghĩa; trung vị thì vẫn đúng khi quá nửa số instance giải được.
- **Vì sao Wilcoxon signed-rank?** Hai cấu hình chạy trên cùng các instance nên dữ liệu bắt cặp, và hiệu của hai runtime không có phân phối chuẩn. Kiểm định này chỉ dùng dấu và thứ hạng của hiệu.
- **Vì sao kiểm định riêng từng mức số agent?** Instance 20 agent và 40 agent của cùng một tệp lồng vào nhau, không độc lập.
- **Vì sao ở 10 agent CBS lại nhanh hơn ECBS?** Chênh lệch chỉ vài mili giây. Giải thích hợp lý nhất là focal search tốn thêm công cho mỗi lần tìm đường, còn bài quá dễ nên không được lợi gì từ việc đó. Nhóm chưa đo riêng điều này; phần profiling sẽ xác nhận.
- **Quy tắc bỏ qua có làm sai success rate không?** Có thể làm thấp đi một chút, vì nó giả định thêm agent không làm instance dễ hơn. Giả định này hợp lý nhưng không phải định lý.
- **Vì sao chỉ so chi phí trên instance chung?** Nếu không, cấu hình mạnh hơn bị tính thêm các instance khó mà cấu hình yếu hơn bỏ lại, và trung bình của nó trông tệ hơn một cách không công bằng.
- **Chi phí tối ưu được biết bằng cách nào?** Khi một cấu hình giải instance với chi phí bằng đúng cận dưới của chính nó. Giá trị này bị loại nếu cấu hình khác tìm được lời giải rẻ hơn.
- **Vì sao validator không dùng hàm phát hiện conflict của solver?** Để một lỗi trong cách solver phát hiện conflict không lặp lại trong bước kiểm tra.
- **Runtime đo cái gì?** Thời gian thực quanh lời gọi solver, do bộ chạy đo. Không tính khởi động Python và đọc bản đồ; có tính mọi bước chuẩn bị bên trong solver.
- **Chạy ba lần cùng lúc ảnh hưởng thế nào?** Chi phí và số node không đổi. Thời gian dài hơn khoảng 16% với các lần chạy từ 1 giây trở lên, đo trên 60 lần chạy thử.
- **Kết quả ECBS so với EECBS có khớp bài báo gốc không?** Có. Bài báo (Li, Ruml và Koenig, AAAI 2021) viết rằng EECBS chưa có cải tiến hơn ECBS trên một số bản đồ và ngang hoặc hơi kém trên các bản đồ khác; trên `random-32-32-20` thì EECBS hơn, và hơn nhiều nhất khi `w` nhỏ. Kết luận "nhanh hơn đáng kể" của bài báo là cho EECBS có thêm bốn cải tiến: bypass, ưu tiên conflict, symmetry reasoning và heuristic WDG. Bài báo cũng dùng 25 scenario loại random mỗi mức và giới hạn 1 phút, nhưng viết bằng C++.
- **Vì sao có ECBS với `w` = 1?** Nó là solver tối ưu thứ hai, viết độc lập với CBS, dùng để đối chiếu chi phí và để tách ảnh hưởng của `w` khỏi ảnh hưởng của cách cài đặt.
