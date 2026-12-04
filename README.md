<p align="center">
  <img src="static/description/icon.png" width="128" alt="Employee NIK Login"/>
</p>

<h1 align="center">Employee NIK Login</h1>

<p align="center">
  Login karyawan ke Odoo menggunakan <strong>NIK + password karyawan</strong>, lengkap dengan reset password via OTP email.
</p>

<p align="center">
  <img alt="Odoo 20.0" src="https://img.shields.io/badge/Odoo-20.0-875A7B"/>
  <img alt="License LGPL-3" src="https://img.shields.io/badge/License-LGPL--3-blue"/>
  <img alt="Python 3" src="https://img.shields.io/badge/Python-3-3776AB"/>
  <img alt="Tests" src="https://img.shields.io/badge/Tests-36%20passing-brightgreen"/>
</p>

---

## Tentang Modul Ini

**Employee NIK Login** adalah modul Odoo 20 yang memungkinkan karyawan masuk ke Odoo
menggunakan **NIK** (Nomor Induk Karyawan) dan **password karyawan** miliknya sendiri,
bukan email/login user Odoo.

Modul ini menambahkan field login khusus pada data karyawan, menyimpan password dalam
bentuk hash satu arah, lalu memetakan karyawan tersebut ke user Odoo yang terhubung
(`hr.employee.user_id`). Dengan begitu, satu user Odoo tetap dapat dipakai bersama oleh
beberapa karyawan, dan Odoo akan memakai karyawan pertama pada company aktif sebagai
karyawan default user tersebut.

Modul juga menyediakan halaman login mandiri (`/employee/login`) dan alur **lupa password
berbasis NIK** yang mengirim OTP 4 digit ke email kantor karyawan.

## Fitur Utama

- **Login dengan NIK** dari halaman login Odoo standar (`/web/login`) maupun halaman khusus `/employee/login`.
- **Password karyawan terpisah** dari password user Odoo, disimpan sebagai hash **PBKDF2-SHA256** (600.000 iterasi).
- **Reset password via OTP email** — kode 4 digit, berlaku 10 menit, maksimal 5 percobaan.
- **Opsi reset Email** tetap tersedia dan memakai alur reset password standar Odoo.
- **Satu user untuk banyak karyawan** — karyawan aktif pertama pada company aktif menjadi karyawan default.
- **Navbar karyawan** menampilkan nama karyawan dan jam berjalan; menu switch company disembunyikan untuk sesi karyawan.
- **Validasi NIK unik** — NIK yang terisi wajib unik, NIK kosong tetap diizinkan.
- **Password minimal 8 karakter** dan disimpan sebagai hash saat create/write.

## Kebutuhan

| Komponen | Keterangan |
| --- | --- |
| Odoo | Versi **20.0** |
| Modul dependensi | `auth_signup`, `hr`, `mail`, `web` |
| Email | Outgoing mail server aktif dan parameter `email_from` terisi |
| Data karyawan | NIK terisi, user Odoo terhubung, dan user aktif |

## Instalasi

1. Salin folder `login_employee` ke direktori addons Odoo.
2. Jalankan Odoo dan buka **Apps**, lalu aktifkan **Update Apps List**.
3. Cari **Employee NIK Login** dan klik **Install**.
4. Konfigurasikan email keluar dan parameter sistem `email_from`
   (Settings → Technical → Parameters → System Parameters) agar OTP dapat dikirim.

## Konfigurasi Awal

### 1. Isi NIK karyawan (wajib dan unik)

Buka **Employees → pilih karyawan → tab Employee Login**, lalu isi field **NIK**.
NIK akan di-trim otomatis, tidak boleh duplikat, dan hanya tersimpan untuk karyawan aktif.

![Mengisi format wajib NIK](static/images/1.%20mengisi%20format%20wajib%20nik.png)

### 2. Hubungkan user Odoo (wajib)

Pastikan karyawan sudah memiliki **User** yang aktif. Login NIK akan memakai user ini
sebagai identitas sesi Odoo.

![Mengisi format wajib user](static/images/2.%20mengisi%20format%20wajib%20user.png)

> **Catatan:** Password login karyawan juga diatur pada tab **Employee Login**
> (field `Employee Login Password`). Nilai yang tampil sudah berupa hash; menulis
> password baru akan menggantikan password lama.

## Cara Login

Buka halaman **`/employee/login`** (atau halaman login Odoo biasa), lalu masukkan
**NIK** dan **password karyawan**.

![Mengisi NIK dan password login](static/images/2.%20mengisi%20nik%20pasword%20login.png)

Jika berhasil, sesi karyawan dibuat dan pengguna diarahkan ke `/employee/home`.
Navbar menampilkan nama karyawan beserta jam berjalan.

![Informasi login berhasil](static/images/3.%20informasi%20login%20berhasil.png)

## Reset Password dengan NIK (OTP)

Klik **Forgot your password?** pada halaman login, lalu pilih metode **NIK**.
Alur reset terdiri dari tiga tahap: **request → verify → update**.

### 1. Buka halaman reset password

![Reset password NIK](static/images/4.%20reset%20password%20nik.png)

### 2. Masukkan NIK yang lupa password-nya

Sistem hanya mengirim OTP jika NIK cocok dengan satu karyawan aktif yang memiliki
email kantor. Pesan notifikasi tetap generik untuk menghindari kebocoran data.

![Isi NIK yang lupa](static/images/5.%20isi%20nik%20yang%20lupa.png)

### 3. Cek OTP di inbox email kantor

Kode OTP 4 digit berlaku **10 menit** dan hanya dapat digunakan sekali.

![Inbox OTP](static/images/6.%20inbox%20otp.png)

### 4. Verifikasi OTP

Masukkan 4 digit OTP. Setelah **5 percobaan salah**, OTP otomatis dibatalkan dan
harus meminta kode baru.

![Verifikasi OTP](static/images/7.%20verify%20OTP.png)

### 5. Masukkan password baru

Password baru minimal **8 karakter** dan harus sama dengan konfirmasi.
Yang diubah hanya password login karyawan, bukan password user Odoo.

![Input password baru](static/images/8.%20Input%20new%20password.png)

### 6. Password berhasil diperbarui

![Update password berhasil](static/images/9.%20update%20password%20berhasil.png)

### 7. Login ulang dengan password baru

![Login ulang dengan password baru](static/images/10.%20login%20ulang%20dengan%20password%20baru.png)

## Alur Login

```mermaid
flowchart TD
    A[Buka /web/login atau /employee/login] --> B[Masukkan NIK + password]
    B --> C{Validasi ResUsers._login}
    C -->|NIK tidak ditemukan| D[Login standar Odoo]
    C -->|NIK & password cocok| E[Set sesi employee_login]
    E --> F[Redirect /employee/home]
    C -->|Password salah| G[AccessDenied / pesan error]
    F --> H[Navbar: nama karyawan + jam]
    H --> I[Logout /employee/logout]
```

## Keamanan dan Detail Teknis

| Aspek | Implementasi |
| --- | --- |
| Hash password | PBKDF2-SHA256, 600.000 iterasi, salt 16 byte acak |
| Validasi password | Minimal 8 karakter, dibatasi 100.000–1.000.000 iterasi saat verifikasi |
| Perbandingan hash | `hmac.compare_digest` (anti timing attack) |
| OTP | 4 digit acak (`secrets`), disimpan sebagai hash, kedaluwarsa 10 menit |
| Batas percobaan OTP | 5 kali, setelah itu OTP dibatalkan |
| Sesi verifikasi OTP | Berlaku 600 detik, terikat pada ID karyawan dan NIK |
| Session keys | `employee_login`, `employee_id`, `employee_name`, `employee_nik` |
| Route utama | `/employee/login`, `/employee/home`, `/employee/logout` (POST + CSRF) |
| Reset password | `/web/reset_password` dengan `reset_method=nik` |

Field yang ditambahkan pada `hr.employee`:

- `employee_nik` — NIK unik untuk login.
- `employee_login_password` — hash password login karyawan.
- `login_reset_otp_hash`, `login_reset_otp_expiration`, `login_reset_otp_attempts` — state OTP reset.

## Struktur Modul

```text
login_employee/
├── __manifest__.py
├── controllers/
│   └── main.py                 # halaman login, home, logout, reset OTP
├── models/
│   ├── hr_employee.py          # field NIK, password hash, constraint
│   ├── ir_http.py              # session_info untuk navbar
│   └── res_users.py            # login NIK pada alur autentikasi Odoo
├── static/
│   ├── description/icon.png
│   ├── images/                 # screenshot dokumentasi
│   └── src/                    # navbar karyawan (OWL)
├── tests/
├── views/
│   ├── employee_login_templates.xml
│   └── hr_employee_views.xml
└── README.md
```

## Menjalankan Tes

```bash
odoo-bin -d <nama_database> -i login_employee \
  --test-tags /login_employee --stop-after-init
```

Cakupan tes: lookup NIK, hashing password, validasi form, alur OTP, dan autentikasi
`res.users._login`.

## Lisensi

Modul ini dirilis dengan lisensi **LGPL-3**.

---

Dibuat dan dipelihara oleh **Mas sepul**.