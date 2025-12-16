import streamlit as st
import geopandas as gpd
import pandas as pd
import folium
from streamlit_folium import st_folium
from shapely.geometry import shape
import numpy as np

# --- CONFIGURATION DE LA PAGE ---
st.set_page_config(layout="wide", page_title="Simulateur Acoustique Rennes")

st.title("🎛️ Jumeau Numérique : Simulateur de Bruit Urbain")
st.markdown("Ne vous contentez pas de voir le bruit. **Agissez dessus.**")

# --- 1. CHARGEMENT DES DONNÉES (Mis en cache pour la rapidité) ---
@st.cache_data
def charger_donnees():
    # Remplacez par VOTRE chemin ou le lien direct
    # Pour l'exemple Streamlit, on utilise souvent des chemins relatifs
    # Assurez-vous que le fichier json est dans le même dossier que app.py
    chemin = "perimetres-des-12-quartiers-de-la-ville-de-rennes.json"
    
    # Si vous n'avez pas le fichier au bon endroit, mettez le chemin absolu avec r""
    # chemin = r"C:\Users\bonne\...\perimetres.json" 
    
    df = pd.read_json(chemin)
    df['geometry'] = df['geo_shape'].apply(lambda x: shape(x['geometry']))
    gdf = gpd.GeoDataFrame(df, geometry='geometry')
    gdf = gdf.set_crs(epsg=4326)
    return gdf

try:
    quartiers = charger_donnees()
except:
    st.error("Erreur : Mettez le fichier .json dans le même dossier que ce script !")
    st.stop()

# --- 2. BARRE LATÉRALE (LES COMMANDES) ---
st.sidebar.header("🛠️ Paramètres de la Ville")

# Option A : Piétonnisation
pieton_centre = st.sidebar.checkbox("🚧 Piétonniser le Centre-Ville", value=False)

# Option B : Vitesse Rocade
vitesse_rocade = st.sidebar.select_slider(
    "🚗 Vitesse sur la Rocade / Périphérique",
    options=["90 km/h (Actuel)", "70 km/h", "50 km/h"],
    value="90 km/h (Actuel)"
)

# Option C : Végétalisation
vegetalisation = st.sidebar.slider("🌳 Niveau de végétalisation (% couverture)", 0, 100, 10)

# --- 3. MOTEUR DE SIMULATION (La logique) ---
def calculer_bruit_simule(row):
    nom = str(row['nom']).lower()
    bruit_base = 65 # Bruit moyen par défaut
    
    # 1. Base selon le type de quartier
    if any(x in nom for x in ["centre", "gare", "saint-martin"]):
        bruit_base = 78
    elif any(x in nom for x in ["rural", "beauregard"]):
        bruit_base = 50
    elif any(x in nom for x in ["cleunay", "maurepas", "blosne"]):
        bruit_base = 72
        
    # 2. Application des modificateurs (L'innovation est ici)
    
    # Si on piétonnise le centre
    if pieton_centre and any(x in nom for x in ["centre", "gare"]):
        bruit_base -= 15 # Enorme réduction
        
    # Si on réduit la vitesse rocade (impacte les quartiers périphériques)
    if any(x in nom for x in ["cleunay", "maurepas", "blosne", "potterie", "beauregard"]):
        if vitesse_rocade == "70 km/h":
            bruit_base -= 3
        elif vitesse_rocade == "50 km/h":
            bruit_base -= 6
            
    # Impact de la végétalisation (partout)
    reduction_veg = vegetalisation / 10 # 100% de veg = -10dB
    bruit_base -= reduction_veg
    
    return int(bruit_base)

# On recalcule les données en direct
quartiers['bruit_simule'] = quartiers.apply(calculer_bruit_simule, axis=1)

# --- 4. AFFICHAGE DE LA CARTE INTERACTIVE ---
# Calcul des métriques globales
bruit_moyen = quartiers['bruit_simule'].mean()
col1, col2 = st.columns([3, 1])

with col1:
    # Création de la carte Folium
    m = folium.Map(location=[48.11, -1.68], zoom_start=12, tiles="CartoDB positron")

    # Fonction de style dynamique
    def style_function(feature):
        bruit = feature['properties']['bruit_simule']
        # Échelle de couleur personnalisée
        if bruit < 55: color = "#2ecc71" # Vert
        elif bruit < 65: color = "#f1c40f" # Jaune
        elif bruit < 75: color = "#e67e22" # Orange
        else: color = "#e74c3c" # Rouge
        
        return {
            'fillColor': color,
            'color': 'black',
            'weight': 1,
            'fillOpacity': 0.6
        }

    folium.GeoJson(
        quartiers,
        style_function=style_function,
        tooltip=folium.GeoJsonTooltip(fields=['nom', 'bruit_simule'], aliases=['Quartier:', 'Bruit (dB):'])
    ).add_to(m)

    st_folium(m, width="100%", height=600)

with col2:
    st.subheader("📊 Résultats en direct")
    st.metric("Bruit Moyen Global", f"{bruit_moyen:.1f} dB", delta=f"{bruit_moyen - 65:.1f} dB ref")
    
    st.write("### Quartiers les plus impactés :")
    top_bruyant = quartiers.sort_values(by="bruit_simule", ascending=False).head(3)
    for index, row in top_bruyant.iterrows():
        st.write(f"🔊 **{row['nom']}** : {row['bruit_simule']} dB")

    if pieton_centre:
        st.success("✅ Le centre-ville est apaisé.")
    if vitesse_rocade == "50 km/h":
        st.info("ℹ️ La circulation périphérique est ralentie.")