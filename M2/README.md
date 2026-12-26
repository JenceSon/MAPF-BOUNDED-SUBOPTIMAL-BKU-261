# M2: ECBS và EECBS (bounded-suboptimal MAPF)

Hai solver cho MAPF, bảo đảm sum-of-costs ≤ w × tối ưu. Python 3.10+, chỉ dùng thư viện chuẩn.

## Cách gọi

```python
from M2 import solve_ecbs, solve_eecbs

grid = ["....",
        ".@..",
        "...."]          # MovingAI: '.' đi được, '@' / 'T' là vật cản; hoặc list 0/1 (1 = vật cản)
starts = [(0, 0), (2, 3)]  # (row, col)
goals = [(2, 3), (0, 0)]

paths, stats = solve_eecbs(grid, starts, goals, timeout=60, w=1.2)
```

- `paths`: một list ô `(row, col)` cho mỗi agent, `paths[i][t]` là vị trí lúc `t`; hết path thì agent đứng yên ở đích. `None` nếu không giải được.
- `stats["status"]`: `"solved"`, `"timeout"` hoặc `"no_solution"` (có agent không tới được đích).
- `stats["soc"]`, `stats["makespan"]`: chi phí lời giải.
- `stats["lb"]`: cận dưới của chi phí tối ưu, vẫn hợp lệ khi timeout.
- `stats["suboptimality_bound"]` = `soc / lb`, luôn ≤ w.
- Số liệu khác: `hl_expanded`, `hl_generated` (node CT), `ll_calls`, `ll_expanded`, `ll_generated` (low level), `runtime_s`. EECBS có thêm `selected_focal`, `selected_open`, `selected_cleanup`, `eps_d_avg`, `eps_h_avg`.

## Quy ước

- Vertex conflict `(a1, a2, cell, t)`: hai agent cùng ở `cell` lúc `t`.
- Edge conflict `(a1, a2, (u, v), t)`: giữa `t` và `t+1`, `a1` đi `u → v`, `a2` đi `v → u`.
- Constraint `(agent, cell, t)` cấm agent ở `cell` lúc `t`; `(agent, (u, v), t)` cấm đi `u → v` từ `t` sang `t+1`.
- Chi phí của một agent = thời điểm nó tới đích và không rời đi nữa.

## File

| File | Nội dung |
|---|---|
| `grid.py` | Đọc bản đồ, ô kề 4 hướng, khoảng cách BFS tới đích |
| `conflicts.py` | `find_conflicts`, `split` (conflict → 2 constraint), conflict-avoidance table |
| `focal_low_level.py` | Low level: focal search trong không gian (ô, thời gian) |
| `ct.py` | Node CT, root, mở rộng node (tách conflict, lập lại đường cho 1 agent) |
| `ecbs.py` | High level ECBS: OPEN theo `lb`, FOCAL theo số conflict |
| `eecbs.py` | High level EECBS: CLEANUP / OPEN / FOCAL và học online `h_hat` |

## Test

Chạy từ thư mục gốc của repo:

```
python -m pytest M2/tests -q
```

Test so kết quả với lời giải tối ưu tính bằng vét cạn trên instance nhỏ, kiểm tra `lb ≤ tối ưu ≤ soc ≤ w × lb`, và kiểm tra mọi lời giải không có conflict.
