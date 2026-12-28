from dataclasses import dataclass


@dataclass(frozen=True)
class BrainrotDefinition:
    brainrot_id: str
    name: str
    rarity: str
    base_value: int


BRAINROT_CATALOG = (
    BrainrotDefinition("tiki_toki_tamborin", "Tiki Toki Tamborín", "Common", 12),
    BrainrotDefinition("pizzapuma_mozzarelli", "Pizzapuma Mozzarelli", "Common", 15),
    BrainrotDefinition("bananini_monopatini", "Bananini Monopatini", "Rare", 20),
    BrainrotDefinition("rana_coheterina", "Rana Coheterina", "Rare", 26),
    BrainrotDefinition("crocodrillo_crostini", "Crocodrillo Crostini", "Epic", 38),
    BrainrotDefinition("miaumiau_frigorino", "MiauMiau Frigorino", "Epic", 48),
    BrainrotDefinition("vespa_pastelina", "Vespa Pastelina", "Legendary", 75),
    BrainrotDefinition("saurio_satelino", "Saurio Satelino", "Legendary", 96),
    BrainrotDefinition("dino_pompelmo", "Dino Pompelmo", "Mythic", 135),
    BrainrotDefinition("rey_tostadone", "Rey Tostadone", "Mythic", 180),
)

BRAINROTS_BY_ID = {
    brainrot.brainrot_id: brainrot for brainrot in BRAINROT_CATALOG
}


def get_brainrot(brainrot_id: str) -> BrainrotDefinition:
    try:
        return BRAINROTS_BY_ID[brainrot_id]
    except KeyError as error:
        raise ValueError(f"unknown brainrot: {brainrot_id}") from error
