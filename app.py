
import sqlite3
import os
import csv
import io

from flask import (
    Flask, render_template, request,
    redirect, url_for, Response
)

app = Flask(__name__)

DATABASE = "/tmp/database.db"

# ==================================
# 1. Database Connection
# ==================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# ==================================
# 2. Initialize Database
# ==================================

def init_db():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS etudiants (
            numero TEXT PRIMARY KEY,
            nom TEXT NOT NULL,
            prenom TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            filiere TEXT NOT NULL,
            niveau TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# ==================================
# 3. Home Page
# ==================================

@app.route("/")
def home():
    return render_template("index.html")


# ==================================
# 4. Add Student
# ==================================

@app.route("/ajouter", methods=["GET", "POST"])
def ajouter():

    if request.method == "POST":

        numero = request.form["numero"].strip()
        nom = request.form["nom"].strip()
        prenom = request.form["prenom"].strip()
        email = request.form["email"].strip()
        filiere = request.form["filiere"].strip()
        niveau = request.form["niveau"].strip()

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO etudiants
                (numero, nom, prenom, email, filiere, niveau)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (numero, nom, prenom, email, filiere, niveau))

            conn.commit()

        except sqlite3.IntegrityError:
            conn.close()
            return "Erreur : Numéro ou email déjà utilisé !"

        conn.close()

        return redirect(url_for("liste_etudiants"))

    return render_template("ajouter.html")


# ==================================
# 5. Display, Search and Filter
# ==================================

@app.route("/etudiants")
def liste_etudiants():

    recherche = request.args.get("recherche", "").strip()
    filiere = request.args.get("filiere", "").strip()
    niveau = request.args.get("niveau", "").strip()

    conn = get_db_connection()

    filieres = conn.execute("""
        SELECT DISTINCT filiere
        FROM etudiants
        ORDER BY filiere
    """).fetchall()

    niveaux = conn.execute("""
        SELECT DISTINCT niveau
        FROM etudiants
        ORDER BY niveau
    """).fetchall()

    sql = "SELECT * FROM etudiants WHERE 1=1"
    params = []

    if recherche:
        sql += """
            AND (
                numero LIKE ?
                OR nom LIKE ?
                OR prenom LIKE ?
                OR email LIKE ?
            )
        """
        valeur = f"%{recherche}%"
        params.extend([valeur, valeur, valeur, valeur])

    if filiere:
        sql += " AND filiere = ?"
        params.append(filiere)

    if niveau:
        sql += " AND niveau = ?"
        params.append(niveau)

    sql += " ORDER BY nom"

    etudiants = conn.execute(sql, params).fetchall()

    conn.close()

    return render_template(
        "etudiants.html",
        etudiants=etudiants,
        filieres=filieres,
        niveaux=niveaux,
        recherche=recherche,
        filiere_selectionnee=filiere,
        niveau_selectionne=niveau
    )


# ==================================
# 6. Export Students to CSV
# ==================================

@app.route("/export-csv")
def export_csv():

    recherche = request.args.get("recherche", "").strip()
    filiere = request.args.get("filiere", "").strip()
    niveau = request.args.get("niveau", "").strip()

    conn = get_db_connection()

    sql = "SELECT * FROM etudiants WHERE 1=1"
    params = []

    if recherche:
        sql += """
            AND (
                numero LIKE ?
                OR nom LIKE ?
                OR prenom LIKE ?
                OR email LIKE ?
            )
        """
        valeur = f"%{recherche}%"
        params.extend([valeur, valeur, valeur, valeur])

    if filiere:
        sql += " AND filiere = ?"
        params.append(filiere)

    if niveau:
        sql += " AND niveau = ?"
        params.append(niveau)

    sql += " ORDER BY nom"

    etudiants = conn.execute(sql, params).fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")

    writer.writerow([
        "Numero",
        "Nom",
        "Prenom",
        "Email",
        "Filiere",
        "Niveau"
    ])

    for etudiant in etudiants:
        writer.writerow([
            etudiant["numero"],
            etudiant["nom"],
            etudiant["prenom"],
            etudiant["email"],
            etudiant["filiere"],
            etudiant["niveau"]
        ])

    # UTF-8 BOM pour afficher correctement les accents dans Excel
    csv_content = "\ufeff" + output.getvalue()

    return Response(
        csv_content,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
                "attachment; filename=liste_etudiants.csv"
        }
    )


# ==================================
# 7. Statistics
# ==================================

@app.route("/statistiques")
def statistiques():

    conn = get_db_connection()

    total = conn.execute(
        "SELECT COUNT(*) FROM etudiants"
    ).fetchone()[0]

    filieres = conn.execute("""
        SELECT filiere, COUNT(*)
        FROM etudiants
        GROUP BY filiere
        ORDER BY filiere
    """).fetchall()

    niveaux = conn.execute("""
        SELECT niveau, COUNT(*)
        FROM etudiants
        GROUP BY niveau
        ORDER BY niveau
    """).fetchall()

    conn.close()

    return render_template(
        "statistiques.html",
        total=total,
        filieres=filieres,
        niveaux=niveaux
    )


# ==================================
# 8. Edit Student
# ==================================

@app.route("/modifier/<numero>", methods=["GET", "POST"])
def modifier(numero):

    conn = get_db_connection()

    etudiant = conn.execute(
        "SELECT * FROM etudiants WHERE numero = ?",
        (numero,)
    ).fetchone()

    if etudiant is None:
        conn.close()
        return "Étudiant introuvable", 404

    if request.method == "POST":

        nom = request.form["nom"].strip()
        prenom = request.form["prenom"].strip()
        email = request.form["email"].strip()
        filiere = request.form["filiere"].strip()
        niveau = request.form["niveau"].strip()

        try:
            conn.execute("""
                UPDATE etudiants
                SET nom = ?, prenom = ?, email = ?,
                    filiere = ?, niveau = ?
                WHERE numero = ?
            """, (nom, prenom, email, filiere, niveau, numero))

            conn.commit()

        except sqlite3.IntegrityError:
            conn.close()
            return "Erreur : cet email est déjà utilisé !"

        conn.close()

        return redirect(url_for("liste_etudiants"))

    conn.close()

    return render_template(
        "modifier.html",
        etudiant=etudiant
    )


# ==================================
# 9. Delete Student
# ==================================

@app.route("/supprimer/<numero>", methods=["POST"])
def supprimer(numero):

    conn = get_db_connection()

    conn.execute(
        "DELETE FROM etudiants WHERE numero = ?",
        (numero,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("liste_etudiants"))


# ==================================
# 10. Run Application
# ==================================

# Initialize database when Vercel loads the application
init_db()

# Run locally
if __name__ == "__main__":
    app.run(debug=True)