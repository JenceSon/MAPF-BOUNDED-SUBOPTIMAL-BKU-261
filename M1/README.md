# M1: CBS (solver tối ưu cho MAPF)

Conflict-Based Search với space-time A* ở tầng thấp, tối thiểu sum-of-costs. Python 3.10+, chỉ dùng thư viện chuẩn.

## Cách gọi

```python
from M1 import solve_cbs

grid = ["...",
        "@.@"]             # MovingAI: '.', 'G', 'S' đi được, ký tự khác là vật cản; hoặc list 0/1 (1 = vật cản)
starts = [(0, 0), (0, 2)]  # (row, col)
goals = [(0, 2), (0, 0)]

paths, stats = solve_cbs(grid, starts, goals, timeout=60)
```

- `paths`: mỗi agent một list ô `(row, col)`, `paths[i][t]` là vị trí lúc `t`; hết path thì agent đứng yên ở đích. Path không có bước chờ thừa ở đích. `None` nếu không giải được.
- `stats["status"]`:
  - `"solved"`: lời giải tối ưu.
  - `"timeout"`: hết thời gian.
  - `"no_solution"`: có agent không tới được đích dù đi một mình.
- `stats["soc"]`, `stats["makespan"]`: chi phí lời giải.
- `stats["lb"]`: cận dưới của chi phí tối ưu. Bằng `soc` khi giải được, vẫn đúng khi timeout.
- Số liệu khác: `hl_expanded`, `hl_generated` (node CT), `ll_calls`, `ll_expanded`, `ll_generated` (tầng thấp), `runtime_s`.

Nếu mọi agent đều tới được đích khi đi một mình nhưng cả nhóm chặn nhau mãi mãi, CBS không tự dừng và trả `"timeout"`.

Chạy qua bộ thực nghiệm của M4:

```
python -m M4.run_one --solver M1:solve_cbs --map random-32-32-20 --scen-set even --scen-id 1 --agents 20
```

## Ba hook cho M3

```python
solve_cbs(grid, starts, goals, timeout=60,
          choose_conflict=..., heuristic=..., bypass=...)
```

| Hook | Trả về | Mặc định |
|---|---|---|
| `choose_conflict(node)` | conflict trong `node.conflicts` sẽ được tách | conflict sớm nhất |
| `heuristic(node)` | `h`, không vượt quá phần chi phí mà lời giải rẻ nhất dưới node cao hơn `node.cost` | 0 |
| `bypass(node, child)` | `True` để node nhận path của `child` thay vì bị tách; chỉ đúng khi `child.cost == node.cost` và `child` ít conflict hơn | không bypass |

Mỗi hook là một hàm, hoặc một chuỗi `"module:function"` để ghi được trong file config JSON của M4, ví dụ `{"solver": "M1:solve_cbs", "args": {"choose_conflict": "M3.conflict_selection:choose_conflict"}}`.

Một node CT (`M1.cbs.CTNode`) có:

- `node.paths`, `node.cost`, `node.conflicts` (mọi conflict, đã sắp theo thời gian).
- `node.constraints()`, `node.constraints_for(agent)`.
- `node.problem.grid`, `node.problem.starts`, `node.problem.goals`.
- `node.parent`, `node.constraint`, `node.depth`.

## Quy ước

Giống M2 và M4:

- Vertex conflict `(a1, a2, cell, t)`: hai agent cùng ở `cell` lúc `t`.
- Edge conflict `(a1, a2, (u, v), t)`: giữa `t` và `t+1`, `a1` đi `u → v`, `a2` đi `v → u`.
- Constraint `(agent, cell, t)` cấm agent ở `cell` lúc `t`; `(agent, (u, v), t)` cấm đi `u → v` từ `t` sang `t+1`.
- Chi phí của một agent là thời điểm nó tới đích và không rời đi nữa.
- `find_conflicts` trả conflict theo thời gian; cùng thời điểm thì đỉnh trước cạnh, rồi theo chỉ số agent.
- OPEN của CBS xếp theo `cost + h`, rồi số conflict ít hơn, rồi node sinh ra trước.

## File

| File | Nội dung |
|---|---|
| `grid.py` | Đọc bản đồ, ô kề 4 hướng, khoảng cách BFS tới đích |
| `conflicts.py` | `find_conflicts`, `split` (conflict → 2 constraint), `path_cost` |
| `low_level.py` | Space-time A* cho một agent, có vertex và edge constraint |
| `cbs.py` | Tầng cao: node CT, OPEN, ba hook, `solve` |
| `animate.py` | Animation đường đi và CBS từng bước |

## Ghi lại từng bước

`solve_cbs(..., trace=True)` thêm `stats["trace"]`: danh sách sự kiện `generate` (node mới, kèm path và conflict), `expand` (conflict được tách), `bypass`, `solution`. Dùng để vẽ cây ràng buộc cho demo.

## Animation

Cần `matplotlib` (đã có trong `M4/requirements.txt`). Tên file quyết định định dạng: `.gif`, hoặc `.mp4` nếu máy có `ffmpeg`.

```
python -m M1.animate paths --demo --out demo_paths.gif
python -m M1.animate cbs --demo --out demo_cbs.gif
python -m M1.animate paths --map random-32-32-20 --scen-set even --scen-id 1 --agents 20 --out cbs_20.gif
python -m M1.animate paths --map warehouse-10-20-10-2-1 --agents 20 --solver M2:solve_eecbs --arg w=1.2 --out eecbs_20.gif
```

- `paths`: các agent đi theo lời giải. Ô vuông viền màu là đích của agent cùng màu.
- `cbs`: CBS từng bước trên instance nhỏ. Bên trái là đường đi của node vừa lấy khỏi OPEN, conflict được tô đỏ; bên phải là cây ràng buộc. Tên file `.png` hoặc `.pdf` thì chỉ lưu hình của bước cuối.
- `--demo` dùng instance nhỏ có sẵn (hai agent đổi chỗ trên lưới 2×3). `--map` đọc instance của benchmark bằng code của M4, nên cần M4 trên nhánh.
- `--solver` nhận solver bất kỳ theo giao diện chung, nên dùng được cho ECBS và EECBS của M2.

## Báo cáo và video

- `report/`: 7 mục của M1 trong báo cáo, được `main.tex` tự chèn vào: `gioi_thieu`, `dinh_nghia`, `do_kho`, `space_time_astar`, `cbs`, `chung_minh_cbs`, `do_phuc_tap_cbs`.
- `VIDEO.md`: dàn ý phần video 6 phút của M1 và các lệnh tạo animation.

## Test

Chạy từ thư mục gốc của repo:

```
python -m pytest M1/tests -q
```

Test so chi phí với lời giải tối ưu tính bằng vét cạn trên instance nhỏ, so `find_conflicts` và space-time A* với cách tính vét cạn, và kiểm tra mọi lời giải không có conflict. Ba test dùng code của M2 và M4 tự bỏ qua khi code đó chưa có trên nhánh.
