# DLS25 Editor

[**⬇ Tải DLS25 Editor cho Windows (Setup.exe)**](https://github.com/Anhtai0806/DLS-25-Editor/raw/refs/heads/main/DLS25-Setup.exe)

Bấm liên kết trên để tải bộ cài trực tiếp. Không dùng **Code → Download ZIP** để tải setup: tệp trong ZIP có thể chỉ là tham chiếu Git LFS và không chạy được. Cần Windows 64-bit.

[**⬇ Download the Windows installer**](https://github.com/Anhtai0806/DLS-25-Editor/raw/refs/heads/main/DLS25-Setup.exe). Do not use **Code → Download ZIP** for the installer: it may contain only a Git LFS pointer. Requires 64-bit Windows.

English | Tiếng Việt

Latest team editing: rename teams, import logos from files or HTTP/HTTPS URLs,
and prepare formation/lineup changes for multiple teams before one backup and install.
Only formations with a valid position template are offered; mouse-wheel scrolling
does not change dropdown selections. Bundled logo encoding dependencies are included.

Cập nhật quản lý đội: sửa tên, chọn logo từ tệp hoặc URL, lưu nháp sơ đồ/đội hình
của nhiều đội rồi bấm **Sao lưu và áp dụng tất cả** một lần. Chỉ hiện sơ đồ có
mẫu vị trí hợp lệ; cuộn chuột không tự đổi lựa chọn. APK và bản sao lưu không đưa lên Git.

## English

DLS25 Editor is a Windows tool for the compatible **DLS25 Debug** game (`com.firsttouchgames.dr25debug`). It connects to one Android phone through ADB, prepares edits locally, backs up the original data, then rebuilds, signs and reinstalls the APK.

### Setup and launch

Requirements:

- Windows, Python with Tkinter, and Android platform-tools (`adb`) in `PATH`.
- A compatible debug game installed on Android, opened at least once.
- USB debugging enabled and exactly one authorized phone connected.
- Android SDK Build-Tools `36.0.0`.
- Android Studio JBR at `C:\Program Files\Android\Android Studio\jbr`.
- The compatible debug game must be signed with the same public key bundled with the editor.

The packaged installer includes Python, Pillow, ADB, Build-Tools, Java and the public debug signing key; it does not include the game. Anyone can use the published private key to sign apps: do not use it to establish trust or for other applications. The editor can update only a compatible game signed with this key. Choose a parent folder during setup; the editor is installed in its own `DLS25Editor` subfolder.

Uninstall through Windows **Installed apps** or `Go_cai_dat.bat` in the installation folder. After confirmation, uninstall permanently deletes the entire installation folder, including backups, user files and the bundled key. The Android game is unaffected.

1. Connect the authorized phone by USB.
2. Confirm `adb devices` shows exactly one device as `device`.
3. Double-click `DLS25_Editor\Chay_ung_dung.bat`.
4. Click **Kết nối điện thoại**.
5. Edit records, then click **Sao lưu và áp dụng tất cả**.

The game is stopped during an update and started afterward. Each update creates a timestamped backup under `DLS25_Editor\backups`; the process can take several minutes.

### Functions

- **In squad**: search and edit players currently in the profile.
- **All players**: search by player name or ID, including players not owned. Editing does not add a player to the squad.
- **Player information**: names, short in-game name, country, height, preferred foot, position, card type and Special year.
- **Appearance and photos**: socks, body type, shared head model, hair style/color, beard and avatar. PNG/JPEG/WebP avatars are center-cropped to 256×256 and change the card photo, not the 3D face.
- **Commentary name**: choose an existing English voice or use the game default.
- **Stats**: edit ten original/current attributes, recalculate OVR, and copy original stats to current stats.
- **Card preview**: an illustrative live preview, not the exact game-rendered card.
- **Teams**: edit long team names, replace compatible Android ETC2 logos, swap a starter with a substitute of the same position code, and apply supported formations.
- **Career stamina patch**: restore up to 20% stamina after a Career match for supported players; other modes are unverified.

### Safety notes

- Back up the game before editing and never unplug the phone during an operation.
- Do not uninstall the game if you need to preserve its profile; the signing key must match.
- Reconnect if the phone data or installed APK changed after loading.
- Some head, hair, beard, body and formation mappings are experimental.
- Do not use the mouse wheel over a dropdown to change its value accidentally; choose values explicitly.

## Tiếng Việt

DLS25 Editor là công cụ Windows dành cho bản game **DLS25 Debug** tương thích (`com.firsttouchgames.dr25debug`). Công cụ kết nối một điện thoại Android qua ADB, giữ thay đổi tạm thời, sao lưu dữ liệu gốc, sau đó xây dựng, ký và cài lại APK.

### Cài đặt và mở ứng dụng

Yêu cầu:

- Windows, Python có Tkinter và Android platform-tools (`adb`) trong `PATH`.
- Điện thoại đã cài game debug tương thích và đã mở game ít nhất một lần.
- Đã bật gỡ lỗi USB, cấp quyền và chỉ kết nối đúng một điện thoại.
- Android SDK Build-Tools `36.0.0`.
- Android Studio JBR tại `C:\Program Files\Android\Android Studio\jbr`.
- Game debug tương thích phải được ký bằng cùng khóa công khai đi kèm editor.

Bộ cài gồm Python, Pillow, ADB, Build-Tools, Java và khóa ký debug công khai; không gồm game. Bất kỳ ai cũng có thể dùng khóa riêng đã công khai này để ký ứng dụng: không dùng khóa để xác nhận độ tin cậy hoặc cho ứng dụng khác. Editor chỉ cập nhật được game tương thích đã ký bằng khóa này. Khi cài, chọn thư mục chứa; chương trình sẽ tạo thư mục con `DLS25Editor` bên trong.

Để gỡ editor, đóng ứng dụng rồi chọn DLS25 Editor trong **Installed apps** của Windows, hoặc chạy `Go_cai_dat.bat` trong thư mục cài đặt, sau đó nhập `YES`. Trình gỡ sẽ **xóa vĩnh viễn toàn bộ thư mục cài đặt**, bao gồm `backups`, `data`, khóa đi kèm và mọi tệp khác trong đó. Hãy chuyển dữ liệu cần giữ ra ngoài trước khi gỡ. Game trên điện thoại không bị gỡ. Các bản cài cũ chưa đăng ký trong Installed apps; cần gỡ hoặc di chuyển chúng trước khi cài bản mới.

1. Cắm điện thoại đã cấp quyền bằng USB.
2. Kiểm tra `adb devices` chỉ có một thiết bị ở trạng thái `device`.
3. Nhấp đúp `DLS25_Editor\Chay_ung_dung.bat`.
4. Bấm **Kết nối điện thoại**.
5. Chỉnh dữ liệu rồi bấm **Sao lưu và áp dụng tất cả**.

Game được đóng trong lúc cập nhật rồi mở lại. Mỗi lần cập nhật tạo bản sao theo thời gian trong `DLS25_Editor\backups`; quá trình có thể mất vài phút.

### Các chức năng

- **Trong đội**: tìm và chỉnh cầu thủ đang có trong hồ sơ.
- **Tất cả cầu thủ**: tìm theo tên hoặc ID, kể cả cầu thủ chưa sở hữu; chỉnh sửa không tự thêm cầu thủ vào đội.
- **Thông tin cầu thủ**: tên, tên ngắn trong game, quốc gia, chiều cao, chân thuận, vị trí, kiểu thẻ và năm Special.
- **Ngoại hình và ảnh**: tất, thân hình, mẫu đầu chung, kiểu/màu tóc, râu và avatar. Avatar PNG/JPEG/WebP được cắt giữa thành 256×256, chỉ đổi ảnh trên thẻ chứ không đổi mặt 3D.
- **Tên bình luận**: chọn bản thu tiếng Anh có sẵn hoặc dùng mặc định của game.
- **Chỉ số**: chỉnh 10 chỉ số Gốc/Hiện tại, tính lại OVR và sao chép Gốc sang Hiện tại.
- **Xem trước thẻ**: hình minh họa cập nhật trực tiếp, không phải ảnh dựng chính xác của game.
- **Đội bóng**: sửa tên dài, thay logo Android ETC2 tương thích, đổi cầu thủ đá chính/dự bị cùng mã vị trí và áp dụng sơ đồ được hỗ trợ.
- **Bản vá thể lực Career**: hồi tối đa 20% thể lực sau trận Career cho cầu thủ được hỗ trợ; chế độ khác chưa xác minh.

### Lưu ý an toàn

- Sao lưu game trước khi chỉnh và không rút cáp khi ứng dụng đang xử lý.
- Không gỡ game nếu muốn giữ hồ sơ; khóa ký phải trùng.
- Kết nối lại nếu dữ liệu điện thoại hoặc APK đã thay đổi sau khi tải.
- Một số ánh xạ mẫu đầu, tóc, râu, thân hình và sơ đồ vẫn đang thử nghiệm.
- Không dùng con lăn chuột trên ô chọn thả xuống để đổi giá trị ngoài ý muốn; hãy chọn giá trị rõ ràng.

### Cấu trúc thư mục

- `DLS25_Editor\editor.py`: ứng dụng giao diện chính.
- `DLS25_Editor\Chay_ung_dung.bat`: file mở ứng dụng.
- `DLS25_Editor\backups`: bản sao lưu trước mỗi lần thay đổi.
- `installer`: mã tạo bộ cài.
