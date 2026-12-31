from pi_status_display.status import collect
from pi_status_display.layout import draw_panel, BOXES
from pi_status_display.settings import layout, linux_user, TILES
s=collect([],True)
cfg=layout({})
print(linux_user(),cfg)
def region(im,i):
    l,t,r,b=BOXES[i]
    return im.crop((l,t,r+1,b+1)).tobytes()
base=draw_panel('Test',s,cfg)
for key in TILES:
    new=draw_panel('Test',s,dict(cfg,tiles=[key]*4))
    assert new.size==(320,170)
    for i in range(4):
        assert region(new,i)==region(new,0)
        if key in cfg['tiles']:
            assert region(new,i)==region(base,cfg['tiles'].index(key))
for username in ['',linux_user(),'Büro','X'*32]:
    im=draw_panel('Test',s,dict(cfg,tiles=['username']*4,username=username))
    if not username: auto=region(im,0)
    if username==linux_user(): assert auto==region(im,0)
    if username=='Büro': assert auto!=region(im,0)
print('OK 10 tile types, 4 positions, automatic user, manual user')
