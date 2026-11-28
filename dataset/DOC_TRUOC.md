# Dữ liệu huấn luyện ảnh cà chua

Giải nén để có thư mục `dataset`. Các ảnh nằm trong `anh`, chia theo bốn lớp. Mở `manifest.csv` để tra ảnh, lớp và tập đã dùng. Tệp CSV dùng UTF-8.

## Bộ ảnh và cách chia

Bộ phân loại dùng 200 ảnh chụp thật. Nguồn gồm TomatoMAP (88 ảnh), iNaturalist (42 ảnh), Flickr (39 ảnh), Wikimedia Commons (31 ảnh). Bộ trước cung cấp 91 ảnh có nhãn ở cấp ảnh. Mười ảnh cận cảnh TomatoMAP-Seg trong gói trước có nhãn đường viền cho từng bộ phận và được lưu riêng ở gói đó. Bốn nhãn ở đây mô tả dấu hiệu nhìn thấy trong ảnh. Nhãn hoa đang nở và quả trên cây có thể cùng xuất hiện trên một cây.

| Dấu hiệu | Tổng số ảnh | Học | Chọn cấu hình | Kiểm tra | Đúng trên tập kiểm tra |
|---|---:|---:|---:|---:|---:|
| Cây con | 48 | 31 | 7 | 10 | 9 |
| Phát triển thân lá | 50 | 32 | 8 | 10 | 9 |
| Hoa đang nở | 51 | 33 | 8 | 10 | 10 |
| Quả trên cây | 51 | 33 | 8 | 10 | 10 |

Tập học có 129 ảnh, tập chọn cấu hình có 31 ảnh và tập kiểm tra có 40 ảnh. Ảnh của cùng cây TomatoMAP hoặc cùng người chụp đã nhận diện trong nguồn cộng đồng ở trong cùng một tập. Cột `group_id` ghi cách nhóm. Nhiều ảnh TomatoMAP từ các cây khác nhau vẫn cùng nền nhà kính. Xem nguồn, tác giả, giấy phép và đường dẫn từng ảnh trong `dataset/manifest.csv`.

Khi phân phối lại ảnh, giữ thông tin ghi công, giấy phép và liên kết ở dòng tương ứng. Một số tệp là bản ảnh do dịch vụ nguồn thu nhỏ, có ghi nguồn tải trong CSV. Augmentation chỉ lật ngang ảnh thuộc tập học trong lúc huấn luyện và không được đếm vào tổng số ảnh.

[Nguồn TomatoMAP](https://doi.org/10.5447/ipk/2025/14) · [Wikimedia Commons](https://commons.wikimedia.org/wiki/Category:Solanum_lycopersicum) · [iNaturalist](https://www.inaturalist.org/taxa/51737-Solanum-lycopersicum) · [Flickr](https://www.flickr.com/)
