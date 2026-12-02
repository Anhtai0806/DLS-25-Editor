# DLS25 Editor

Canonical source: `distribution/DLS25_Editor` in this repository.
Team changes (including local/URL logos) are drafts until **Sao lưu và áp dụng tất cả**.
The formation dropdown only lists formations with a unique, valid position template.

Mã nguồn chính nằm tại `distribution/DLS25_Editor`. Có thể sửa nhiều đội và cầu thủ
trước khi bấm **Sao lưu và áp dụng tất cả**. Danh sách sơ đồ chỉ hiện các mẫu có thể áp dụng.

English | [Tiếng Việt](#tiếng-việt)

DLS25 Editor is a Windows editor for the compatible **DLS25 Debug** build. It connects to one Android phone through ADB, reads the game data, lets you prepare several edits, then backs up and applies them in one operation.

> This tool is for `com.firsttouchgames.dr25debug`. It is not intended for the retail DLS game or another package/version.

## English

### Requirements

- Windows and Python with Tkinter.
- A compatible DLS25 Debug APK installed on the phone: `com.firsttouchgames.dr25debug`.
- Android platform-tools (`adb`) available in `PATH`.
- USB debugging enabled, with exactly one authorized phone connected.
- Android SDK Build-Tools `36.0.0`.
- Android Studio JBR at `C:\Program Files\Android\Android Studio\jbr`.
- The signing key used by the installed debug game at `%USERPROFILE%\.android\debug.keystore`, with alias `androiddebugkey` and password `android`.

The packaged installer normally includes Python, Pillow, ADB, Build-Tools and Java. It does not include the game APK or the signing key.

### Setup and launch

1. Install the compatible debug game on the Android phone.
2. Open the game once, enable **USB debugging**, connect the phone by USB, and authorize the computer.
3. Make sure only one device appears as `device` in `adb devices`.
4. Double-click `Chay_ung_dung.bat` in this folder. The batch file runs `python editor.py`.
5. Click **Kết nối điện thoại** and wait until the player and team lists load.
6. Edit one or more records. Changes are held locally in the editor until you click **Sao lưu và áp dụng tất cả**.

The game is stopped while data is being changed and started again afterward. Each save creates a timestamped folder under `backups` containing the original APK and/or data files. Saving may take several minutes because the APK is rebuilt, aligned, signed and installed again.

### Editor functions

#### Player editing

- **Trong đội / In squad**: browse and search players currently in the profile.
- **Tất cả cầu thủ / All players**: search by name or player ID and edit players that are not currently owned as well. Editing does not add a player to the squad.
- **Thông tin / Information**: first name, last name, short in-game name, country, height, preferred foot, position, card type and Special year.
- **Ngoại hình & ảnh / Appearance & photos**: socks length, body type, shared head model, hair style, hair color, beard style and player avatar.
- **Avatar**: choose PNG/JPEG/WebP; the image is center-cropped to 256×256 and stored as a game photo override. This changes the card photo, not the 3D face in a match.
- **English commentary name**: choose an existing voice recording or return to the game default. It does not create a new recording or change the displayed name.
- **Chỉ số / Stats**: edit the ten stored attributes in the original and current columns. The editor recalculates original and current OVR and can copy original stats to current stats.
- **Card preview**: shows an illustrative card preview and updates while editing; it is not the exact card rendered by the game.
- **Country, hair, beard and head galleries**: searchable selectors/reference images are provided where available.

#### Team editing

- Search and select a team in **Đội bóng / Teams**.
- **Sửa tên / Edit name**: update the long team name in the supported language/catalog data. The short name is not changed.
- **Sửa tên viết tắt trong trận / Edit match abbreviation**: edit the match abbreviation independently of the long name.
- **Đội hình ra sân / Starting lineup**: the pitch on the right shows the eleven starters in formation. Click a player, choose a substitute, then click **Lưu nháp thay cầu thủ**. The player keeps their shirt number and takes the selected slot.
- **Sửa logo / Edit logo**: replace the Android ETC2 team logo using PNG/JPEG/WebP when the team has the required original textures. Pillow and the bundled `etcpak` dependency are required for this operation.
- **Logo preview**: selecting a team shows its saved logo. A replacement from a file or URL appears immediately with **Logo nháp · chưa áp dụng**; after saving, the preview uses the saved game texture. The bundled `texture2ddecoder` reads existing logos.
- **Sửa đội hình / Edit lineup**: hold Ctrl and select one starting player and one substitute, then swap them while preserving the pitch slots. Players with special roles cannot be swapped.
- **Áp dụng sơ đồ / Apply formation**: change a supported formation. The tool keeps the existing eleven players, so an unusual position assignment may occur. Only formation codes with a known data pattern are safe to use; codes 3 and 20 have been checked more directly.

#### Transfers

- Open **Chuyển nhượng**, choose a source, player and receiving club or **Đội của tôi**.
- Choose a reserve to replace an outgoing starter, and optionally a starter to replace at the destination. Goalkeepers must replace goalkeepers; squad limits are checked.
- Click **Lưu nháp chuyển nhượng** for each move, then **Sao lưu và áp dụng tất cả** once. **Bỏ tất cả thay đổi nháp** discards all unsaved player, team and transfer edits.
- Transfers cost no currency and synchronize club registrations, lineups and special roles. National-team memberships are preserved.
- When receiving a player into your squad, the native club registration remembers their previous club, slot, shirt and roles. The game hides owned players from opponents; after **Release** they can play for that club again. An explicit transfer to another club replaces this return destination. Players with no club have no return destination; old transfers that already removed it cannot be reconstructed automatically.
- Incoming owned cards reuse available recovery/market stats. Moving an owned player out removes their owned card; clubs use catalog stats, so trained card upgrades do not carry into the club.

#### Export the full game and squad

Connect the source phone, apply pending edits, and return to the game's main menu.
Open **Xuất APK → Xuất game và đội hình…** and choose a new APK filename.
The editor reads the current installed APK and save directly from that phone,
temporarily stopping and reopening the game. It does not reinstall or write game data.

The APK includes all bundled game resources and patches, the current player/team
tables, owned squad, trained attributes, manager/formation/roles, currency, Career
progress and custom player photos. A new installation starts from this saved profile;
it creates a new local session instead of carrying the source phone's session token.
Only applied phone data is exported; drafts must be applied first.

Send that APK to the receiving Android phone and install it. Installing over an
existing copy preserves that phone's existing save and does not import the bundled
profile. This feature does not erase or replace an existing save. No signing key,
ADB authorization, advertising identifiers or native save caches are copied into the APK.

#### Other supported patch

- The Career stamina patch can restore up to 20% of the stamina bar after a Career match for players included in the game energy list. Other game modes have not been verified.

### Safe-use notes

- Back up the phone/game before editing. Never unplug the phone while an operation is running.
- Do not uninstall the game if you need to preserve its current profile; the debug signing key must match for Android to accept an update.
- If the phone data or installed APK changes after connection, reconnect before applying edits.
- If installation or writing fails, the editor attempts to reinstall the backup APK and restore the backed-up profile/player data.
- Do not use the mouse wheel over a dropdown to change its value accidentally. Select a value explicitly; this is especially important for positions, card types, appearance fields and stats.
- Experimental or only partially verified items are labeled in the UI/notes. In particular, some head, hair, beard, body and formation mappings still need in-game verification.

## Tiếng Việt

### Xuất toàn bộ game và đội hình cho máy khác

1. Kết nối điện thoại nguồn; áp dụng hết thay đổi nháp bằng **Sao lưu và áp dụng tất cả**.
2. Về menu chính trong game, mở tab **Xuất APK** của Editor.
3. Bấm **Xuất game và đội hình…**, chọn tên APK mới và chờ thông báo hoàn tất.
4. Gửi APK sang máy Android khác, mở tệp và cài mới để nhận hồ sơ đã chỉnh.

APK giữ game, tài nguyên, các bản sửa, đội hình sở hữu, chỉ số đã luyện, vai trò,
tiền, tiến trình Career, bảng cầu thủ/CLB và ảnh tùy chỉnh đang lưu trên điện thoại.
Game nguồn chỉ tạm đóng để đọc dữ liệu rồi mở lại; Editor không cài lại hay ghi
dữ liệu game khi xuất. Phiên đăng nhập cục bộ được tạo mới trên máy nhận.

Nếu máy nhận đã có game này, cài đè sẽ giữ hồ sơ cũ của máy nhận, không tự thay bằng
đội hình trong APK. Chức năng xuất không xóa dữ liệu trên bất kỳ máy nào.

### Giới thiệu

DLS25 Editor là công cụ Windows dùng để chỉnh dữ liệu của bản **DLS25 Debug** tương thích. Công cụ kết nối với một điện thoại Android qua ADB, đọc dữ liệu game, cho phép chuẩn bị nhiều thay đổi rồi sao lưu và áp dụng cùng lúc.

> Công cụ chỉ làm việc với package `com.firsttouchgames.dr25debug`, không dành cho bản DLS thương mại hoặc phiên bản/package khác.

### Yêu cầu

- Máy Windows và Python có Tkinter.
- Điện thoại đã cài APK DLS25 Debug tương thích: `com.firsttouchgames.dr25debug`.
- Android platform-tools, trong đó có `adb`, đã có trong `PATH`.
- Đã bật gỡ lỗi USB và chỉ kết nối đúng một điện thoại đã cấp quyền.
- Android SDK Build-Tools `36.0.0`.
- Android Studio JBR tại `C:\Program Files\Android\Android Studio\jbr`.
- Khóa ký bản debug tại `%USERPROFILE%\.android\debug.keystore`, alias `androiddebugkey`, mật khẩu `android`.

Bộ cài đặt đóng gói thường đã gồm Python, Pillow, ADB, Build-Tools và Java; không gồm game APK hoặc khóa ký.

### Cài đặt và mở ứng dụng

1. Cài bản game debug tương thích vào điện thoại Android.
2. Mở game một lần, bật **Gỡ lỗi USB**, cắm cáp và chấp nhận cấp quyền cho máy tính.
3. Bảo đảm `adb devices` chỉ hiển thị một thiết bị ở trạng thái `device`.
4. Nhấp đúp `Chay_ung_dung.bat` trong thư mục này. File sẽ chạy `python editor.py`.
5. Bấm **Kết nối điện thoại** và chờ danh sách cầu thủ/đội tải xong.
6. Chỉnh một hoặc nhiều mục. Thay đổi chỉ được giữ tạm trong ứng dụng cho đến khi bấm **Sao lưu và áp dụng tất cả**.

Khi lưu, game được đóng, APK được xây dựng/căn chỉnh/ký/cài lại rồi game được mở lại. Mỗi lần lưu tạo bản sao trong `backups`, gồm APK và/hoặc dữ liệu gốc. Quá trình có thể mất vài phút.

### Các chức năng

#### Chỉnh cầu thủ

- **Trong đội**: xem và tìm cầu thủ đang có trong hồ sơ.
- **Tất cả cầu thủ**: tìm theo tên hoặc ID, kể cả cầu thủ chưa sở hữu; chỉnh sửa không tự thêm cầu thủ vào đội.
- **Thông tin**: tên, họ, tên ngắn trong game, quốc gia, chiều cao, chân thuận, vị trí, kiểu thẻ và năm Special.
- **Ngoại hình & ảnh**: độ dài tất, thân hình, mẫu đầu chung, kiểu tóc, màu tóc, kiểu râu và avatar.
- **Avatar**: chọn PNG/JPEG/WebP; ảnh được cắt giữa thành 256×256 và lưu thành ảnh thay thế của game. Chức năng này chỉ đổi ảnh trên thẻ, không đổi mặt 3D trong trận.
- **Tên bình luận tiếng Anh**: chọn bản thu đã có hoặc dùng mặc định của game; không tạo giọng mới và không đổi tên hiển thị.
- **Chỉ số**: chỉnh 10 chỉ số ở cột Gốc và Hiện tại, tự tính lại OVR, hoặc sao chép chỉ số Gốc sang Hiện tại.
- **Xem trước thẻ**: hiển thị thẻ minh họa và cập nhật khi chỉnh; không phải ảnh dựng chính xác của game.
- **Bộ chọn quốc gia/tóc/râu/mẫu đầu**: có tìm kiếm hoặc ảnh tham khảo khi tài nguyên có sẵn.

#### Chỉnh đội bóng

- Tìm và chọn đội trong tab **Đội bóng**.
- **Sửa tên**: cập nhật tên dài trong dữ liệu ngôn ngữ/catalog được hỗ trợ; không đổi tên viết tắt.
- **Sửa tên viết tắt trong trận**: chỉnh riêng tên viết tắt, không đổi tên dài.
- **Đội hình ra sân**: sân bên phải hiển thị 11 cầu thủ theo sơ đồ. Bấm cầu thủ trên sân, chọn người dự bị và bấm **Lưu nháp thay cầu thủ**. Cầu thủ giữ số áo của mình và nhận vị trí vừa chọn.
- **Sửa logo**: thay logo Android ETC2 bằng PNG/JPEG/WebP nếu đội có đủ texture gốc; thao tác này cần Pillow và `etcpak` đi kèm.
- **Xem trước logo**: chọn đội để xem logo đã lưu trong game. Khi đổi ảnh từ tệp hoặc URL, ảnh mới hiện ngay với nhãn **Logo nháp · chưa áp dụng**. Sau khi lưu thành công, ảnh xem trước đọc lại từ dữ liệu game đã lưu.
- **Sửa đội hình**: giữ Ctrl chọn một cầu thủ đá chính và một cầu thủ dự bị, sau đó đổi chỗ và giữ nguyên vị trí trên sân. Cầu thủ có vai trò đặc biệt không đổi được.
- **Áp dụng sơ đồ**: đổi sơ đồ được hỗ trợ. Công cụ giữ nguyên 11 cầu thủ hiện có nên có thể tạo vị trí không tự nhiên; chỉ nên dùng mã có mẫu dữ liệu đã biết, trong đó mã 3 và 20 đã được kiểm tra rõ hơn.

#### Chuyển nhượng

- Mở tab **Chuyển nhượng**, chọn nguồn, cầu thủ và CLB nhận hoặc **Đội của tôi**.
- Chọn dự bị thay người rời đội nếu cần, và chọn đá chính/dự bị ở đội nhận. Thủ môn phải thay thủ môn; ứng dụng kiểm tra quân số và sức chứa thực tế.
- Bấm **Lưu nháp chuyển nhượng** cho từng lượt, rồi **Sao lưu và áp dụng tất cả** một lần. **Bỏ tất cả thay đổi nháp** hủy toàn bộ nháp cầu thủ, đội bóng và chuyển nhượng chưa lưu.
- Chuyển trực tiếp không trừ tiền, đồng bộ đăng ký CLB, đội hình và vai trò. Đăng ký đội tuyển quốc gia được giữ nguyên.
- Khi nhận vào Đội của tôi, Editor giữ đăng ký CLB cũ, vị trí, số áo và vai trò để ghi nhớ đội trở về. Game ẩn cầu thủ đang sở hữu khỏi đối thủ; sau **Release**, họ có thể thi đấu lại cho CLB cũ. Chuyển sang CLB khác bằng Editor sẽ cập nhật đội trở về. Cầu thủ không có CLB thì không có đội để trả; các lượt chuyển cũ đã xóa đăng ký không tự khôi phục được.
- Cầu thủ nhận vào đội dùng lại chỉ số thẻ mua lại/thị trường nếu có. Chuyển cầu thủ sở hữu ra CLB sẽ xóa thẻ sở hữu; CLB dùng chỉ số danh mục nên không giữ nâng cấp của thẻ đã luyện.

#### Bản vá khác

- Bản vá thể lực Career có thể hồi tối đa 20% thanh thể lực sau mỗi trận Career cho cầu thủ có trong danh sách năng lượng. Các chế độ khác chưa được kiểm tra.

### Lưu ý an toàn

- Hãy sao lưu dữ liệu trước khi chỉnh và không rút cáp khi ứng dụng đang xử lý.
- Không gỡ game nếu muốn giữ hồ sơ hiện tại; khóa ký debug phải trùng thì Android mới chấp nhận cập nhật.
- Nếu dữ liệu điện thoại hoặc APK đã thay đổi sau khi kết nối, hãy kết nối lại trước khi áp dụng.
- Nếu cài đặt/ghi dữ liệu thất bại, ứng dụng sẽ cố gắng cài lại APK và phục hồi dữ liệu từ bản sao lưu.
- Không dùng con lăn chuột trên ô chọn thả xuống để thay đổi giá trị ngoài ý muốn. Hãy chọn giá trị bằng thao tác chọn rõ ràng, nhất là vị trí, kiểu thẻ, ngoại hình và chỉ số.
- Một số ánh xạ mẫu đầu, tóc, râu, thân hình và sơ đồ vẫn là thử nghiệm hoặc chưa được xác minh đầy đủ trong game.

### Cấu trúc thư mục chính

- `editor.py`: ứng dụng giao diện chính.
- `Chay_ung_dung.bat`: file mở ứng dụng trên Windows.
- `data/`: APK và dữ liệu tạm được tạo trong quá trình kết nối/lưu.
- `backups/`: bản sao lưu theo thời điểm trước mỗi lần thay đổi.
- `images/`: ảnh tham khảo mẫu đầu, tóc, râu và tài nguyên hiển thị.

### Đồng bộ đội hình và vai trò

Trước khi ghi, Editor đối chiếu đội hình với thẻ sở hữu và danh sách đăng ký,
đồng thời xử lý vai trò còn trỏ vào cầu thủ dự bị hoặc đã rời đội. Với bản debug
được hỗ trợ, thay đổi đội hình/vai trò được bảo vệ khỏi yêu cầu cũ đang chờ gửi
trong lần đăng nhập đầu tiên; sau đó người chơi vẫn đổi đội hình bình thường.
Bản game khác mã đã kiểm tra sẽ bị từ chối trước khi ghi thay đổi này.

Chi tiết cho lập trình viên và cách xây dựng lại bản vá: [vendor/roster_sync/README.md](vendor/roster_sync/README.md).
