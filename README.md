# enumcost-lab

**Chi phí vòng đời của việc chia sẻ ánh xạ enumeration giữa các
collection, tối ưu exact trên mọi phân hoạch chia sẻ**: chia sẻ một
ánh xạ enumeration loại bỏ đăng ký trùng và chuyển đổi định danh,
nhưng một collection nhỏ mà phần tử của nó được đăng ký muộn trong
nhóm sẽ phải trả cho một mảng dày dài, phần lớn là lỗ trống — mỗi lần
quét. Lab này định nghĩa mô hình chi phí tường minh, liệt kê toàn bộ
phân hoạch chia sẻ (số Bell) làm oracle, và đo khi nào chia sẻ thắng,
khi nào thua, heuristic nào gãy, và đánh giá chọn lọc bằng cận dưới
tiết kiệm được bao nhiêu lần đánh giá exact — mọi chi phí là
`Fraction` exact.

Lấy cảm hứng từ *Lifecycle Cost Modeling for Shared Enumeration and
Redundant Computation Elimination* (Wang & Wang, arXiv:2612.36869,
nộp 22/12/2026) — chia sẻ ánh xạ enumeration giảm ánh xạ trùng/chuyển
đổi định danh nhưng có thể phình bộ nhớ collection nhỏ nhận định danh
lớn; mô hình chi phí vòng đời tái dựng thứ tự đăng ký đầu tiên và tăng
trưởng instance để ước lượng khởi tạo, relocation, quét và enumeration
phụ thêm; cận dưới dẫn dắt đánh giá exact chọn lọc; optimizer thực thi
viết lại layout và loại bỏ tính toán thừa, đơn giản hoá count cũng
điều chỉnh chi phí phân hoạch; tác giả báo cáo speedup xác nhận ở
10/23 trường hợp, 2 trường hợp chậm hơn nhưng tốn ít bộ nhớ hơn, và
đánh giá chọn lọc giữ nguyên lựa chọn exhaustive replay với tổng trung
vị thời gian sinh 127,952 → 8,630 giây trên 9 trường hợp phân tích.
**Lab này chỉ đọc abstract**, không tái lập MEMOIR/ADE hay số liệu của
tác giả; mô hình, trọng số chi phí và optimizer dưới đây do lab tự
định nghĩa tường minh.

## Mô hình của lab

- `n` collection, mỗi collection là một tập phần tử trên vũ trụ chung,
  kèm bộ đếm sử dụng: số lần quét (scan), enumeration, count, và số
  định danh chuyển đổi giữa từng cặp collection. Một thứ tự đăng ký
  đầu tiên toàn cục (hoán vị của hợp mọi phần tử) ghi lại thứ tự phần
  tử được đăng ký lần đầu trong toàn chương trình.
- **Phân hoạch chia sẻ** nhóm các collection; mỗi nhóm dùng chung một
  ánh xạ enumeration gán định danh nguyên dày cho hợp phần tử của
  nhóm theo thứ tự đăng ký đầu tiên. Mỗi collection lưu mảng dày đánh
  chỉ số theo định danh, nên độ dài mảng của nó là
  `định danh lớn nhất của phần tử của nó + 1`.
- Thành phần chi phí vòng đời (trọng số mặc định): khởi tạo 4/phần tử
  phân biệt của nhóm (chia sẻ loại đăng ký trùng), relocation 1/bản
  sao khi ánh xạ nhân đôi dung lượng, lưu trữ 1/ô mảng, quét và
  enumeration 1/ô mỗi lần (đi qua cả lỗ trống), chuyển đổi định danh
  2/phần tử nếu khác nhóm và 0 nếu cùng nhóm, count 1/ô mỗi lần.
- **Optimizer thực thi** trên trace thao tác: scan/count/enumerate/
  convert lặp lại mà collection liên quan chưa bị mutate thì thừa và
  bị loại bỏ; count của collection bằng đúng hợp của nhóm được trả lời
  từ kích thước ánh xạ (đơn giản hoá count). Vì đơn giản hoá count phụ
  thuộc phân hoạch, nó làm thay đổi chi phí phân hoạch — hai giai đoạn
  tương tác thật.
- **Đánh giá chọn lọc**: cận dưới mỗi phân hoạch tính exact khởi
  tạo/relocation/chuyển đổi (chỉ phụ thuộc cách nhóm) nhưng tính các
  hạng mảng theo số phần tử riêng của collection (mảng không bao giờ
  ngắn hơn), cộng thêm sàn exact cho collection chứa phần tử đăng ký
  cuối cùng của nhóm (độ dài mảng của nó đúng bằng kích thước hợp).
  Đánh giá exact theo thứ tự cận tăng dần, dừng khi cận chạm chi phí
  exact tốt nhất — giữ nguyên tối ưu exhaustive.
- Heuristic đối chứng: gộp tham lam (agglomerative), tách tham lam từ
  chia sẻ-tất-cả (divisive), local search dời-một-collection từ hai
  cực. Oracle: census toàn bộ phân hoạch, n=7 là 877 phân hoạch.

## Phát hiện chính (số liệu từ `benchmarks/bench.py`, seed cố định)

- **Vị trí đăng ký quyết định, không phải kích thước**: collection 1
  phần tử nhập nhóm với collection 200 phần tử — nếu phần tử của nó
  đăng ký đầu tiên (vị trí 0) chia sẻ thắng ở mọi số lần quét (1.266
  so 1.270 tại 10 lần quét); đăng ký ở vị trí 10 đã thua ngay cả khi
  không quét lần nào (1.266 so 1.260, chỉ riêng lưu trữ mảng phình);
  đăng ký cuối cùng (vị trí 199) và quét 10 lần thì chia sẻ đắt gấp
  2,72 lần tách riêng (3.455 so 1.270). Ngưỡng lật nằm rất sớm: vị trí
  1 còn thắng khi quét ≤1 lần, thua khi quét 10 lần.
- **Chế độ sử dụng quyết định hình dạng tối ưu** (census n=7, 40
  instance/chế độ): scan-heavy tối ưu không bao giờ là chia sẻ-tất-cả
  (24 tách-tất-cả, 16 phân hoạch nội tại), chia sẻ-tất-cả đắt hơn tối
  ưu trung bình 1,312 lần; conversion-heavy tối ưu luôn là
  chia sẻ-tất-cả (40/40) và tách-tất-cả đắt gấp 5,946 lần; balanced
  ở giữa (36 chia sẻ-tất-cả, 4 nội tại). Không cực nào an toàn: chọn
  sai cực tốn 31% đến 494% tuỳ chế độ.
- **Heuristic gãy theo chế độ, local search thì không** (trong mẫu):
  gộp tham lam tối ưu mọi instance scan-heavy/conversion-heavy nhưng
  gãy 1/40 balanced (gap tối đa 1,38%); tách tham lam gãy 4/40
  scan-heavy (gap tối đa 4,14%) — nó kẹt vì tách một collection khỏi
  nhóm lớn không đủ lợi, phải tách hai cùng lúc; local search
  dời-một từ cả hai cực chạm tối ưu mọi instance cả ba chế độ.
- **Cận dưới chọn lọc mạnh hay yếu tuỳ thành phần chi phí chi phối**:
  đánh giá exact trung bình 1,1/877 phân hoạch ở conversion-heavy và
  11,1/877 ở balanced (cận tính exact chuyển đổi — thành phần chi
  phối), nhưng 235,8/877 ở scan-heavy, nơi chi phí nằm ở độ phình mảng
  mà cận chỉ chặn dưới được một phần. Bản cận đầu không có sàn
  phần-tử-cuối phải đánh giá 874/877 ở scan-heavy; thêm sàn exact đó
  cắt xuống 252 (đo trên 20 instance) — và trong mọi trường hợp lựa
  chọn cuối cùng trùng exhaustive, kiểm bằng assert trong bench/test.
- **Cùng collection, chỉ xáo thứ tự đăng ký**: chi phí tối ưu dao động
  1.471–1.564 (tỉ lệ 1,063) trên 30 thứ tự của cùng một instance, dù
  phân hoạch tối ưu không đổi trong mẫu này — thứ tự đăng ký là một
  biến chi phí thật ngay cả khi quyết định chia sẻ ổn định.
- **Chồng lấp phải đủ lớn mới đáng chia sẻ**: hai collection 100 phần
  tử, không quét/chuyển đổi, chồng lấp k phần tử — chia sẻ chỉ thắng
  từ k≥21 (k=20: 1.255 so 1.254; k=25: 1.230; k=100: 727 so 1.254),
  vì tiết kiệm khởi tạo trùng phải trả cho mảng phình của cả hai phía
  và relocation của ánh xạ hợp lớn hơn. Relocation tự nó bị chặn:
  số bản sao khi nhân đôi dung lượng là 2^⌈log2 m⌉−1, tỉ lệ copies/m
  dao động 1,02–1,64 theo vị trí của m so với lũy thừa của hai.
- **Đơn giản hoá count đổi quyết định phân hoạch**: ở chế độ
  count-heavy (n=6), bật đơn giản hoá count làm phân hoạch tối ưu
  thay đổi ở 9/30 instance và giảm chi phí tối ưu trung bình 42,5% —
  tối ưu phân hoạch trước rồi mới chạy optimizer thực thi là tối ưu
  sai bài toán, đúng như abstract gợi ý.
- **Optimizer trace**: loại bỏ thao tác thừa giảm chi phí trace xuống
  còn 0,124 lần khi không có mutation, 0,309 lần khi mutate mỗi 10
  thao tác, 0,594 lần khi mutate mỗi 3 thao tác — kết quả mọi thao
  tác giống hệt bản không tối ưu (kiểm bằng test), mutation là thứ
  duy nhất giới hạn việc loại bỏ.
- **Số nhóm tối ưu không đơn điệu theo chồng lấp**: quét xác suất
  phần tử thuộc collection p=0,05→0,9 (n=7, balanced), số nhóm tối ưu
  trung bình đi 1,05 → 1,30 → 1,15 → 1,00 → 1,00: chồng lấp rất thấp
  vẫn chia sẻ vì chuyển đổi chi phối, chồng lấp vừa mới tách, chồng
  lấp cao chia sẻ trở lại nhờ khử trùng khởi tạo.

## Chạy

```bash
python3 -m unittest discover -s tests   # 22 test
python3 -m benchmarks.bench             # 8 bảng số liệu trên
```

Thư viện chuẩn thuần, không phụ thuộc ngoài.

## English summary

A lab-defined lifecycle cost model for shared enumeration mappings,
inspired by the abstract of arXiv:2612.36869 (abstract only; no
reproduction of MEMOIR/ADE or the authors' numbers). Collections with
scan/enumerate/count/conversion usage counters are grouped by a sharing
partition; each group assigns dense identifiers in first-registration
order, and each collection pays for a dense array whose length is its
largest identifier + 1. Exact `Fraction` costs cover initialization
(deduplicated by sharing), relocation under doubling growth, storage,
scanning holes, cross-group identifier conversion, and counts.
Findings: a 1-element collection joining a 200-element group wins only
if its element was registered first — registered last and scanned 10
times, sharing costs 2.72x separating; the optimal partition shape is
regime-driven (scan-heavy never all-shared, conversion-heavy always,
wrong extreme costs 1.31x–5.95x); greedy merge/split each fail in a
different regime while move-one local search matched the exhaustive
optimum throughout; lower-bound selective evaluation needs 1.1–11.1 of
877 exact evaluations when conversion dominates but 235.8 when scan
inflation does, always preserving the exhaustive choice; count
simplification flips the optimal partition in 9/30 count-heavy
instances, so partition selection and execution optimization genuinely
interact. Pure standard library; 22 tests, 8 benchmark tables.

## Giấy phép

MIT — xem `LICENSE`.
