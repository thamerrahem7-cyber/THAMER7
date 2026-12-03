def MultiContentEntryText(pos=(0,0),size=(0,0),font=0,flags=0,text="",color=None,color_sel=None,backcolor=None,backcolor_sel=None,**k):
    assert isinstance(pos[0],int) and isinstance(size[0],int), (pos,size)
    for c in (color,color_sel,backcolor,backcolor_sel):
        assert c is None or isinstance(c,int), c
    return {"pos":pos,"size":size,"font":font,"flags":flags,"text":text,"color":color,"color_sel":color_sel,"bg":backcolor,"bg_sel":backcolor_sel}
def MultiContentEntryPixmapAlphaBlend(pos=(0,0), size=(0,0), png=None, **k):
    assert png, "missing png"
    return {"pos": pos, "size": size, "png": png}
