# Windows setup for Website

This bundle contains deployment files for the public repository:
https://github.com/narfy4/Website

## Important prerequisites

- Windows 10 version 1809 or later / Windows 11
- Internet connection
- Administrator permission for installing system software
- WinGet (Microsoft App Installer)
- The repository's `backups/` directory containing:
  - `formula1.sql`
  - `astronomy_db.dump`
- The repository's `datasets/star_images/` and `datasets/uploaded_star_images/` directories

The setup script installs missing Git, Python 3.11, PostgreSQL 18, and MySQL Server 8.0 where possible. PostgreSQL and MySQL installation/configuration includes interactive vendor installers. Follow their prompts:
- PostgreSQL: keep port 5432, use superuser `postgres`, set a password, and install command-line tools.
- MySQL: use MySQL Installer, choose Server Only, install MySQL Server 8.0.x, keep port 3306, use account `root`, and set a password.
- Do not remove or overwrite existing database installations.

## Getting the project

If Git is already installed:

```powershell
git clone https://github.com/narfy4/Website.git
cd Website
```

If Git is not installed, download the repository ZIP from GitHub, extract it, and open PowerShell in the extracted `Website` folder. The setup script will install Git for future updates.

## Run setup

Open PowerShell in the project root and run this one-line command:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force; .\setup.ps1
```

The script:
1. Requests administrator permission.
2. Installs missing prerequisites.
3. Creates `.venv` using Python 3.11.
4. Installs `requirements.txt`.
5. Creates `.env` without displaying database passwords.
6. Restores a database only when it is missing or exists but has no tables.
7. Leaves populated databases unchanged.
8. Tests Flask initialization and database reflection.

The setup script does not drop databases or use `pg_restore --clean`.

## Start the website later

```powershell
.\start.ps1
```

Open http://127.0.0.1:5000 in a browser. Press Ctrl+C in PowerShell to stop Flask.

## Notes

- `ASTROMETRY_API_KEY` is optional during setup. Without it, Astrometry.net plate-solving features will not authenticate.
- `.env` is local and must never be committed.
- Database backups are restored locally; they do not include the database server software.
- The setup script expects the default local ports and accounts currently hardcoded by the application: MySQL `root@localhost:3306` and PostgreSQL `postgres@localhost:5432`.
- The app's current `run.py` enables Flask debug mode. Use this setup for local development, not production hosting.
- If a database already contains tables, setup deliberately leaves it alone. If it is an unrelated or partial database, inspect it manually before deciding how to proceed.
