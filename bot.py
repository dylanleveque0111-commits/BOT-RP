import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import random
from datetime import datetime

# ─────────────────────────────────────────
#  CONFIG
# ─────────────────────────────────────────
TOKEN = os.environ.get("TOKEN")          # ← Token via variable d'environnement (Railway)
DATA_FILE = "fiches.json"
ARCHIVE_CHANNEL_NAME = "archives-perso"
MJ_ROLE_NAME = "MJ"

# ─────────────────────────────────────────
#  INTENTS & BOT
# ─────────────────────────────────────────
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

# ─────────────────────────────────────────
#  UTILITAIRES JSON
# ─────────────────────────────────────────
def charger_fiches() -> dict:
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def sauvegarder_fiches(data: dict):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def est_mj(interaction: discord.Interaction) -> bool:
    return any(r.name == MJ_ROLE_NAME for r in interaction.user.roles)

# ─────────────────────────────────────────
#  EVENTS
# ─────────────────────────────────────────
@bot.event
async def on_ready():
    await tree.sync()
    print(f"✅ {bot.user} est en ligne !")
    print(f"   Serveurs connectés : {len(bot.guilds)}")
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="le Royaume | /aide"
        )
    )

# ─────────────────────────────────────────
#  /AIDE
# ─────────────────────────────────────────
@tree.command(name="aide", description="Affiche toutes les commandes du bot RP")
async def aide(interaction: discord.Interaction):
    embed = discord.Embed(title="📖 Bot RP — Commandes disponibles", color=0x8B0000)
    embed.add_field(
        name="📁 Fiches Personnages",
        value=(
            "`/archives_perso [nom] [lien]` — Archive une fiche Google Drive\n"
            "   ↳ Joueur : archive son propre perso\n"
            "   ↳ MJ : archive n'importe quel perso + peut assigner un joueur\n"
            "`/perso [nom]` — Reçoit la fiche en MP\n"
            "`/recap` — Liste tous les persos enregistrés\n"
            "`/statut [nom] [statut]` — Modifie le statut *(MJ only)*\n"
            "`/supprimer_perso [nom]` — Supprime une fiche *(MJ only)*"
        ),
        inline=False
    )
    embed.add_field(
        name="📓 Journal de Session",
        value=(
            "`/session_debut [titre]` — Démarre une nouvelle session *(MJ only)*\n"
            "`/session_fin [resume]` — Clôture la session en cours *(MJ only)*\n"
            "`/session_log [texte]` — Ajoute un événement important *(MJ only)*\n"
            "`/historique` — Affiche les dernières sessions"
        ),
        inline=False
    )
    embed.add_field(
        name="🎲 Dés",
        value=(
            "`/dé [faces]` — Lance un dé (ex: `/dé 20`)\n"
            "`/dés [nombre] [faces]` — Lance plusieurs dés (ex: `/dés 3 6`)"
        ),
        inline=False
    )
    embed.add_field(
        name="📣 Annonces",
        value="`/evenement [titre] [description]` — Publie un event *(MJ only)*",
        inline=False
    )
    embed.set_footer(text="Les commandes MJ nécessitent le rôle « MJ »")
    await interaction.response.send_message(embed=embed, ephemeral=True)

# ─────────────────────────────────────────
#  /ARCHIVES_PERSO
# ─────────────────────────────────────────
@tree.command(name="archives_perso", description="Archive la fiche d'un personnage via lien Google Drive")
@app_commands.describe(
    nom="Nom du personnage à archiver",
    lien="Lien Google Drive vers la fiche",
    joueur="(MJ only) Joueur qui incarne ce personnage"
)
async def archives_perso(
    interaction: discord.Interaction,
    nom: str,
    lien: str,
    joueur: discord.Member = None
):
    fiches = charger_fiches()
    cle = nom.lower().strip()
    est_mj_user = est_mj(interaction)

    if not lien.startswith("https://"):
        await interaction.response.send_message("❌ Le lien doit commencer par `https://`", ephemeral=True)
        return

    if joueur and not est_mj_user:
        await interaction.response.send_message("❌ Seul un **MJ** peut assigner une fiche à un autre joueur.", ephemeral=True)
        return

    if cle in fiches and not est_mj_user:
        ancien_joueur = fiches[cle].get("joueur_id")
        if ancien_joueur and ancien_joueur != interaction.user.id:
            await interaction.response.send_message(
                f"❌ La fiche de **{nom}** appartient à un autre joueur. Seul le MJ peut la modifier.", ephemeral=True
            )
            return

    if est_mj_user:
        joueur_id = joueur.id if joueur else fiches.get(cle, {}).get("joueur_id")
    else:
        joueur_id = interaction.user.id

    fiches[cle] = {
        "nom_affiche": nom.strip(),
        "lien": lien,
        "joueur_id": joueur_id,
        "statut": fiches.get(cle, {}).get("statut", "✅ Actif"),
        "date_ajout": fiches.get(cle, {}).get("date_ajout", datetime.now().strftime("%d/%m/%Y")),
        "derniere_maj": datetime.now().strftime("%d/%m/%Y à %H:%M")
    }
    sauvegarder_fiches(fiches)

    channel = discord.utils.get(interaction.guild.text_channels, name=ARCHIVE_CHANNEL_NAME)
    if channel:
        embed = _embed_fiche(fiches[cle])
        await channel.send(embed=embed)
        confirmation = f"✅ Fiche de **{nom}** archivée dans {channel.mention} !"
    else:
        confirmation = f"✅ Fiche de **{nom}** enregistrée ! *(crée le channel `#{ARCHIVE_CHANNEL_NAME}` pour l'affichage automatique)*"

    await interaction.response.send_message(confirmation, ephemeral=True)

# ─────────────────────────────────────────
#  /PERSO
# ─────────────────────────────────────────
@tree.command(name="perso", description="Reçois la fiche d'un personnage en message privé")
@app_commands.describe(nom="Nom du personnage")
async def perso(interaction: discord.Interaction, nom: str):
    fiches = charger_fiches()
    cle = nom.lower().strip()

    if cle not in fiches:
        suggestions = [f["nom_affiche"] for k, f in fiches.items() if nom.lower() in k]
        msg = f"❌ Aucun personnage nommé **{nom}** trouvé."
        if suggestions:
            msg += f"\n💡 Tu voulais dire : **{', '.join(suggestions[:3])}** ?"
        await interaction.response.send_message(msg, ephemeral=True)
        return

    fiche = fiches[cle]
    embed = _embed_fiche(fiche)

    try:
        await interaction.user.send(embed=embed)
        await interaction.response.send_message(f"📬 La fiche de **{fiche['nom_affiche']}** t'a été envoyée en MP !", ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message(embed=embed, delete_after=30)
        await interaction.followup.send("⚠️ Tes MPs sont fermés. La fiche s'effacera dans **30 secondes**.", ephemeral=True)

# ─────────────────────────────────────────
#  /RECAP
# ─────────────────────────────────────────
@tree.command(name="recap", description="Affiche la liste de tous les personnages archivés")
async def recap(interaction: discord.Interaction):
    fiches = charger_fiches()

    if not fiches:
        await interaction.response.send_message("📭 Aucune fiche archivée pour l'instant. Utilise `/archives_perso` pour en ajouter !", ephemeral=True)
        return

    embed = discord.Embed(
        title="📚 Récapitulatif des Personnages",
        description=f"**{len(fiches)} personnage(s)** enregistré(s)\nUtilise `/perso [nom]` pour consulter une fiche.",
        color=0x4B0082
    )

    ordre_statut = {"✅ Actif": 0, "🩸 Blessé": 1, "⛓️ Emprisonné": 2, "🌀 Disparu": 3, "😴 Inactif": 4, "💀 Mort": 5}
    fiches_triees = sorted(fiches.values(), key=lambda f: ordre_statut.get(f["statut"], 99))

    for f in fiches_triees:
        joueur_txt = f"<@{f['joueur_id']}>" if f.get("joueur_id") else "*Non assigné*"
        maj_txt = f.get("derniere_maj", f["date_ajout"])
        embed.add_field(
            name=f"{f['statut']} — {f['nom_affiche']}",
            value=f"👤 Joueur : {joueur_txt}\n🗓️ Mis à jour : {maj_txt}",
            inline=True
        )

    embed.set_footer(text="Bot RP • /perso [nom] pour voir la fiche complète")
    await interaction.response.send_message(embed=embed, ephemeral=True)

# ─────────────────────────────────────────
#  /STATUT (MJ only)
# ─────────────────────────────────────────
@tree.command(name="statut", description="Modifie le statut d'un personnage (MJ only)")
@app_commands.describe(nom="Nom du personnage", statut="Nouveau statut")
@app_commands.choices(statut=[
    app_commands.Choice(name="✅ Actif",        value="✅ Actif"),
    app_commands.Choice(name="🩸 Blessé",       value="🩸 Blessé"),
    app_commands.Choice(name="💀 Mort",         value="💀 Mort"),
    app_commands.Choice(name="⛓️ Emprisonné",   value="⛓️ Emprisonné"),
    app_commands.Choice(name="🌀 Disparu",      value="🌀 Disparu"),
    app_commands.Choice(name="😴 Inactif",      value="😴 Inactif"),
])
async def statut(interaction: discord.Interaction, nom: str, statut: str):
    if not est_mj(interaction):
        await interaction.response.send_message("❌ Seul un **MJ** peut modifier les statuts.", ephemeral=True)
        return

    fiches = charger_fiches()
    cle = nom.lower().strip()
    if cle not in fiches:
        await interaction.response.send_message(f"❌ Personnage **{nom}** introuvable.", ephemeral=True)
        return

    ancien_statut = fiches[cle]["statut"]
    fiches[cle]["statut"] = statut
    fiches[cle]["derniere_maj"] = datetime.now().strftime("%d/%m/%Y à %H:%M")
    sauvegarder_fiches(fiches)

    embed = discord.Embed(title="🔄 Statut mis à jour", color=0xFFD700)
    embed.add_field(name="Personnage", value=fiches[cle]["nom_affiche"], inline=True)
    embed.add_field(name="Avant", value=ancien_statut, inline=True)
    embed.add_field(name="Maintenant", value=statut, inline=True)
    embed.set_footer(text=f"Modifié par {interaction.user.display_name}")
    await interaction.response.send_message(embed=embed)

# ─────────────────────────────────────────
#  /SUPPRIMER_PERSO (MJ only)
# ─────────────────────────────────────────
@tree.command(name="supprimer_perso", description="Supprime définitivement une fiche (MJ only)")
@app_commands.describe(nom="Nom du personnage à supprimer")
async def supprimer_perso(interaction: discord.Interaction, nom: str):
    if not est_mj(interaction):
        await interaction.response.send_message("❌ Seul un **MJ** peut supprimer des fiches.", ephemeral=True)
        return

    fiches = charger_fiches()
    cle = nom.lower().strip()
    if cle not in fiches:
        await interaction.response.send_message(f"❌ Personnage **{nom}** introuvable.", ephemeral=True)
        return

    nom_affiche = fiches[cle]["nom_affiche"]
    del fiches[cle]
    sauvegarder_fiches(fiches)
    await interaction.response.send_message(f"🗑️ Fiche de **{nom_affiche}** supprimée définitivement.", ephemeral=True)

# ─────────────────────────────────────────
#  JOURNAL DE SESSION
# ─────────────────────────────────────────
JOURNAL_FILE = "journal.json"

def charger_journal() -> list:
    if not os.path.exists(JOURNAL_FILE):
        return []
    with open(JOURNAL_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def sauvegarder_journal(data: list):
    with open(JOURNAL_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def session_en_cours() -> dict | None:
    journal = charger_journal()
    if journal and journal[-1].get("ouverte"):
        return journal[-1]
    return None

@tree.command(name="session_debut", description="Démarre une nouvelle session RP (MJ only)")
@app_commands.describe(titre="Titre de la session (ex: L'attaque du château)")
async def session_debut(interaction: discord.Interaction, titre: str):
    if not est_mj(interaction):
        await interaction.response.send_message("❌ Seul un **MJ** peut démarrer une session.", ephemeral=True)
        return

    if session_en_cours():
        await interaction.response.send_message("⚠️ Une session est déjà en cours ! Utilise `/session_fin` avant d'en démarrer une nouvelle.", ephemeral=True)
        return

    journal = charger_journal()
    numero = len(journal) + 1
    journal.append({
        "numero": numero,
        "titre": titre,
        "date_debut": datetime.now().strftime("%d/%m/%Y à %H:%M"),
        "date_fin": None,
        "resume": None,
        "evenements": [],
        "ouverte": True
    })
    sauvegarder_journal(journal)

    embed = discord.Embed(
        title=f"📓 Session #{numero} — {titre}",
        description="La session a démarré ! Les événements importants peuvent être ajoutés avec `/session_log`.",
        color=0x2ECC71
    )
    embed.set_footer(text=f"Démarrée par {interaction.user.display_name} • {datetime.now().strftime('%d/%m/%Y à %H:%M')}")
    await interaction.response.send_message(embed=embed)

@tree.command(name="session_fin", description="Clôture la session en cours (MJ only)")
@app_commands.describe(resume="Résumé de ce qui s'est passé pendant la session")
async def session_fin(interaction: discord.Interaction, resume: str):
    if not est_mj(interaction):
        await interaction.response.send_message("❌ Seul un **MJ** peut clôturer une session.", ephemeral=True)
        return

    journal = charger_journal()
    if not journal or not journal[-1].get("ouverte"):
        await interaction.response.send_message("❌ Aucune session en cours. Utilise `/session_debut` pour en démarrer une.", ephemeral=True)
        return

    session = journal[-1]
    session["ouverte"] = False
    session["date_fin"] = datetime.now().strftime("%d/%m/%Y à %H:%M")
    session["resume"] = resume
    sauvegarder_journal(journal)

    embed = discord.Embed(
        title=f"📕 Session #{session['numero']} terminée — {session['titre']}",
        color=0xE74C3C
    )
    embed.add_field(name="📝 Résumé", value=resume, inline=False)
    if session["evenements"]:
        embed.add_field(name="⚡ Événements notés", value="\n".join(f"• {e}" for e in session["evenements"]), inline=False)
    embed.add_field(name="🕐 Début", value=session["date_debut"], inline=True)
    embed.add_field(name="🕐 Fin", value=session["date_fin"], inline=True)
    embed.set_footer(text=f"Clôturée par {interaction.user.display_name}")
    await interaction.response.send_message(embed=embed)

@tree.command(name="session_log", description="Ajoute un événement important à la session en cours (MJ only)")
@app_commands.describe(texte="Description de l'événement (ex: Aldric a trouvé l'épée légendaire)")
async def session_log(interaction: discord.Interaction, texte: str):
    if not est_mj(interaction):
        await interaction.response.send_message("❌ Seul un **MJ** peut ajouter des logs.", ephemeral=True)
        return

    journal = charger_journal()
    if not journal or not journal[-1].get("ouverte"):
        await interaction.response.send_message("❌ Aucune session en cours. Démarre une session avec `/session_debut`.", ephemeral=True)
        return

    horodatage = datetime.now().strftime("%H:%M")
    journal[-1]["evenements"].append(f"[{horodatage}] {texte}")
    sauvegarder_journal(journal)

    await interaction.response.send_message(
        f"📌 Événement ajouté à la session **#{journal[-1]['numero']}** : *{texte}*",
        ephemeral=True
    )

@tree.command(name="historique", description="Affiche les dernières sessions archivées")
async def historique(interaction: discord.Interaction):
    journal = charger_journal()

    if not journal:
        await interaction.response.send_message("📭 Aucune session enregistrée pour l'instant.", ephemeral=True)
        return

    embed = discord.Embed(
        title="📚 Historique des Sessions",
        description=f"**{len(journal)} session(s)** enregistrée(s)",
        color=0x3498DB
    )

    # Affiche les 5 dernières sessions
    for session in reversed(journal[-5:]):
        statut_txt = "🟢 En cours" if session.get("ouverte") else "🔴 Terminée"
        nb_events = len(session.get("evenements", []))
        resume_txt = session["resume"] if session.get("resume") else "*Pas encore de résumé*"
        # Tronquer le résumé si trop long
        if len(resume_txt) > 100:
            resume_txt = resume_txt[:97] + "..."

        embed.add_field(
            name=f"#{session['numero']} — {session['titre']} {statut_txt}",
            value=f"📅 {session['date_debut']}\n📝 {resume_txt}\n⚡ {nb_events} événement(s)",
            inline=False
        )

    embed.set_footer(text="Les 5 dernières sessions • /session_debut pour en créer une")
    await interaction.response.send_message(embed=embed, ephemeral=True)

# ─────────────────────────────────────────
#  /DÉ
# ─────────────────────────────────────────
@tree.command(name="dé", description="Lance un dé (ex: /dé 20)")
@app_commands.describe(faces="Nombre de faces du dé (6, 10, 20, 100…)")
async def de_simple(interaction: discord.Interaction, faces: int):
    if faces < 2:
        await interaction.response.send_message("❌ Un dé doit avoir au moins 2 faces !", ephemeral=True)
        return
    if faces > 10000:
        await interaction.response.send_message("❌ Maximum 10 000 faces.", ephemeral=True)
        return

    resultat = random.randint(1, faces)
    couleur, emoji = _couleur_de(resultat, faces)

    embed = discord.Embed(title=f"{emoji} Lancer de d{faces}", description=f"# {resultat}", color=couleur)
    embed.set_footer(text=f"Lancé par {interaction.user.display_name}")
    await interaction.response.send_message(embed=embed)

# ─────────────────────────────────────────
#  /DÉS
# ─────────────────────────────────────────
@tree.command(name="dés", description="Lance plusieurs dés (ex: /dés 3 6 pour 3d6)")
@app_commands.describe(nombre="Nombre de dés", faces="Nombre de faces par dé")
async def des_multiples(interaction: discord.Interaction, nombre: int, faces: int):
    if not (1 <= nombre <= 20):
        await interaction.response.send_message("❌ Entre 1 et 20 dés seulement.", ephemeral=True)
        return
    if not (2 <= faces <= 10000):
        await interaction.response.send_message("❌ Faces : entre 2 et 10 000.", ephemeral=True)
        return

    resultats = [random.randint(1, faces) for _ in range(nombre)]
    total = sum(resultats)
    detail = " + ".join(f"**{r}**" for r in resultats)

    embed = discord.Embed(title=f"🎲 Lancer de {nombre}d{faces}", color=0xFFD700)
    embed.add_field(name="Dés", value=detail, inline=False)
    embed.add_field(name="Total", value=f"**{total}**", inline=False)
    embed.set_footer(text=f"Lancé par {interaction.user.display_name}")
    await interaction.response.send_message(embed=embed)

# ─────────────────────────────────────────
#  /EVENEMENT (MJ only)
# ─────────────────────────────────────────
@tree.command(name="evenement", description="Publie un événement RP (MJ only)")
@app_commands.describe(titre="Titre de l'événement", description="Description de l'événement")
async def evenement(interaction: discord.Interaction, titre: str, description: str):
    if not est_mj(interaction):
        await interaction.response.send_message("❌ Seul un **MJ** peut publier des événements.", ephemeral=True)
        return

    embed = discord.Embed(title=f"⚔️ {titre}", description=description, color=0xDC143C)
    embed.set_author(name=f"Annonce du MJ — {interaction.user.display_name}")
    embed.set_footer(text=datetime.now().strftime("%d/%m/%Y à %H:%M"))
    await interaction.channel.send("@here", embed=embed)
    await interaction.response.send_message("✅ Événement publié !", ephemeral=True)

# ─────────────────────────────────────────
#  UTILITAIRES
# ─────────────────────────────────────────
def _embed_fiche(fiche: dict) -> discord.Embed:
    embed = discord.Embed(title=f"📋 {fiche['nom_affiche']}", color=0x2F4F4F)
    embed.add_field(name="Statut", value=fiche["statut"], inline=True)
    if fiche.get("joueur_id"):
        embed.add_field(name="Joueur", value=f"<@{fiche['joueur_id']}>", inline=True)
    embed.add_field(name="Archivé le", value=fiche["date_ajout"], inline=True)
    if fiche.get("derniere_maj"):
        embed.add_field(name="Dernière MAJ", value=fiche["derniere_maj"], inline=True)
    embed.add_field(name="📄 Fiche complète", value=f"[Ouvrir sur Google Drive]({fiche['lien']})", inline=False)
    embed.set_footer(text="Bot RP • /perso [nom] pour consulter")
    return embed

def _couleur_de(resultat: int, faces: int):
    ratio = resultat / faces
    if ratio == 1.0:    return 0xFFD700, "🏆"
    elif ratio >= 0.8:  return 0x00FF7F, "✨"
    elif ratio <= 0.05: return 0xFF0000, "💀"
    elif ratio <= 0.2:  return 0xFF6347, "😬"
    else:               return 0x7289DA, "🎲"

# ─────────────────────────────────────────
#  LANCEMENT
# ─────────────────────────────────────────
bot.run(TOKEN)
