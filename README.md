# Source code for Schwarz-Bunte-Seiten-Berlin

This is the source code of https://schwarz-bunte-seiten-berlin.org.

A super simple flask app using PostgreSQL.

## Setup

```
mise install
```

### Environment Variables

Copy `.env.sample` to `.env` and edit the values as needed.

Create the hashed password with
`bcrypt.hashpw("your password here".encode('utf-8'), bcrypt.gensalt(10)).decode('utf-8')`

Note: starting docker will initialize the database (see `db/init.sql`) with hardcoded table names. You might want to adapt that. Also, the code assumes that the l10n table is called "{TABLE_NAME}_lang".

## Run

```
docker compose up
```

Open the browser at localhost:5000.


## L10n

* Edit `l10n/source.json`
* run `python l10n_creation.py`
* `l10n/l.py` gets updated which is imported in the code

## Admin Interface

* Can be accessed at `/organize`
* The password is set in `.env`

## Customization

Feel free to use the code for similar projects in your cities or regions.

While some texts in .html files are Berlin specific and need to be adapted, the code itself is generic.

You will also have to add custom images like `static/header.webp`.
