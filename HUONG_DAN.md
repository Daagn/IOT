# Nhận diện dấu hiệu sinh trưởng của cà chua

## Mở ứng dụng

Trên Windows 64-bit, giải nén toàn bộ gói ứng dụng và mở `CaChua.exe`. Chọn ảnh, rồi chọn hệ trồng nếu biết. Ứng dụng hiển thị giai đoạn dự đoán và gợi ý dinh dưỡng định tính để bạn tham khảo. Khi kết quả chưa chắc chắn, bạn có thể chọn dấu hiệu mình nhìn thấy để đọc gợi ý tương ứng. Người trồng quyết định cách chăm sóc.

## Bộ ảnh và cách chia

Bộ phân loại dùng 200 ảnh chụp thật. Nguồn gồm TomatoMAP (88 ảnh), iNaturalist (42 ảnh), Flickr (39 ảnh), Wikimedia Commons (31 ảnh). Bộ trước cung cấp 91 ảnh có nhãn ở cấp ảnh. Mười ảnh cận cảnh TomatoMAP-Seg trong gói trước có nhãn đường viền cho từng bộ phận và được lưu riêng ở gói đó. Bốn nhãn ở đây mô tả dấu hiệu nhìn thấy trong ảnh. Nhãn hoa đang nở và quả trên cây có thể cùng xuất hiện trên một cây.

| Dấu hiệu | Tổng số ảnh | Học | Chọn cấu hình | Kiểm tra | Đúng trên tập kiểm tra |
|---|---:|---:|---:|---:|---:|
| Cây con | 48 | 31 | 7 | 10 | 9 |
| Phát triển thân lá | 50 | 32 | 8 | 10 | 9 |
| Hoa đang nở | 51 | 33 | 8 | 10 | 10 |
| Quả trên cây | 51 | 33 | 8 | 10 | 10 |

Tập học có 129 ảnh, tập chọn cấu hình có 31 ảnh và tập kiểm tra có 40 ảnh. Ảnh của cùng cây TomatoMAP hoặc cùng người chụp đã nhận diện trong nguồn cộng đồng ở trong cùng một tập. Cột `group_id` ghi cách nhóm. Nhiều ảnh TomatoMAP từ các cây khác nhau vẫn cùng nền nhà kính. Xem nguồn, tác giả, giấy phép và đường dẫn từng ảnh trong `dataset/manifest.csv`.

## Kết quả

Mô hình nhận đúng **38/40 ảnh kiểm tra (95,0%)**. Macro-F1 là **0.950** trên thang 0–1, tính F1 cho từng lớp rồi lấy trung bình. Trong 40 ảnh, 36 ảnh đạt ngưỡng để gợi ý theo dự đoán và 36 ảnh trong số này đúng lớp. Có 4 ảnh cần đối chiếu dấu hiệu. Các chỉ số đo nhận diện hình ảnh. Gợi ý dinh dưỡng là nội dung tham khảo soạn theo giai đoạn, chưa được đánh giá bằng thử nghiệm bón phân.

Để kiểm tra khi đổi góc chụp, mô hình còn được chạy trên 120 ảnh chụp xa tán cây của một nhà kính khác. Đối chiếu theo ba nhóm giai đoạn của nguồn, mô hình khớp 52/120 ảnh (43,3%). Phép đối chiếu gộp cây con và phát triển thân lá thành nhóm sinh trưởng sớm. Nhãn nguồn là giai đoạn của cả luống theo ngày chụp. Số ảnh khớp trên số ảnh từng giai đoạn lần lượt là 52/52 cho sinh trưởng sớm, 0/40 cho ra hoa và 0/28 cho mang quả. Trong 13 ảnh đạt ngưỡng gợi ý ở phép thử này, 0 ảnh khớp nhãn của nguồn. Khi sử dụng ứng dụng, nên chụp từng cây để nhìn rõ lá thật, hoa đang mở hoặc quả gắn trên cành. [Dữ liệu ảnh chụp xa](https://github.com/Dalaoyuan2020/greenhouse-tomato-canopy-dataset)

`evaluation.json` lưu kết quả từng lớp và ma trận nhầm lẫn. `test_predictions.csv` và `greenhouse_predictions.csv` lưu dự đoán từng ảnh. Điểm mô hình hiển thị trong ứng dụng là điểm phân loại. Phân bố giống cây, người chụp và bối cảnh ảnh sẽ ảnh hưởng tới kết quả ở vườn khác.

## Huấn luyện và chạy bằng Python

Bộ mã hóa ảnh DINOv2-small (ONNX, INT8) được giữ cố định. Mô hình mới học bộ phân loại trên đặc trưng của toàn khung, sử dụng chuẩn hóa L2, ảnh lật ngang của tập học và trọng số theo lớp/nhóm. Cấu hình của bộ phân loại và hệ số nhiệt độ được chọn trên tập chọn cấu hình. Tập kiểm tra được giữ riêng. Trọng số đã huấn luyện lưu trong `classifier.npz`.

Để huấn luyện lại, giải nén gói dữ liệu bên cạnh `train.py` để có `dataset/manifest.csv`. Trong thư mục ứng dụng, chạy các lệnh sau bằng Python 64-bit có Tkinter.

```powershell
python -m pip install -r requirements-train.txt
python train.py --manifest dataset/manifest.csv --out ket_qua_moi
```

Để dự đoán với bản mô hình đã cung cấp, dùng `CaChua.exe` hoặc `python predict.py "duong-dan-anh.jpg"` sau khi cài thư viện. Mã, bộ mã hóa và bảng dự đoán đi kèm đủ để đối chiếu kết quả.

Nguồn bộ mã hóa gồm [DINOv2](https://github.com/facebookresearch/dinov2) và [bản ONNX đã dùng](https://huggingface.co/onnx-community/dinov2-small/tree/8b1f705a3a7f6f062f6bdd21986c1583d3ef105d). Giấy phép có trong `LICENSE-DINOv2.txt`. Thông tin ghi công từng ảnh được giữ trong gói dữ liệu.
