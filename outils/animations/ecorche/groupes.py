import re, numpy as np
G=['deltoid','pectoralis','trapezius','triceps','biceps brachii|brachialis','tibia$|calcaneal|patella','semitend|semimemb']
def groupe(noms):
    """Numéro de groupe : les chefs d'un même muscle partagent le même, donc pas de trait entre eux."""
    return np.array([next((1000+i for i,r in enumerate(G) if re.search(r,str(n))),k) for k,n in enumerate(noms)])
