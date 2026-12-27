"""Silver Samurai can be thrown while he crouches (patches/samurai_crouch_throw.patch).

  python tools/autotest/run.py --file samurai_crouch_throw

An opponent walks up to him until they touch and presses forward and HP. The thrower's
act 30 is a throw, 20 a normal attack. On the original game Ryu's and Magneto's throws come
out as their s.HP against his crouch, and reach him standing. From behind they reach his crouch on both.
"""
from dsl import test


def thrown(s):
    """The thrower's act after the press: 30 a throw, 20 a normal."""
    def look(r):
        acts = r.values('w', 'act')
        bug = s.original and s.expect_miss
        return r.true((30 not in acts and 20 in acts) if bug else 30 in acts, "the thrower's act",
                      '20, a normal attack (the bug)' if bug else '30, a throw', acts)
    s.check('throw', look)


def walk_up(who, down, miss):
    @test('samurai_crouch_throw', f"{who}'s throw on Silver Samurai {'crouching' if down else 'standing'}",
          p1=f'{who}+ken+akuma', p2='silver_samurai+cyclops+cable', original=True)
    def _(s):
        s.expect_miss = miss
        s.neutral()
        s.place(-90.0, 60.0)
        if down:
            s.p2.hold(2)
        s.wait(40)
        s.watch('w', act=s.pt[0].act)
        s.p1.hold(6)
        s.wait(70)
        s.p1.hold(6, 'HP')
        s.wait(3)
        s.p1.release()
        s.wait(30)
        s.unwatch('w')
        s.p2.release()
        thrown(s)


for who in ('ryu', 'magneto', 'spider_man', 'zangief'):
    walk_up(who, True, miss=who != 'zangief')
for who in ('ryu', 'magneto'):
    walk_up(who, False, miss=False)


def from_behind(who):
    """Behind his crouching HK, which he can't turn out of: the throw comes on its last frames."""
    @test('samurai_crouch_throw', f"{who}'s throw from behind, on the end of Silver Samurai's crouching HK",
          p1=f'{who}+ken+akuma', p2='silver_samurai+cyclops+cable', original=True)
    def _(s):
        s.expect_miss = False
        s.neutral()
        s.place(-90.0, 60.0)
        s.wait(20)
        s.watch('w', act=s.pt[0].act)
        s.p2.hold(2, 'HK')
        s.wait(4)
        s.p2.release()
        s.place(160.0, 60.0)
        s.p1.hold(4)
        s.wait(30)
        s.p1.hold(4, 'HP')
        s.wait(3)
        s.p1.release()
        s.wait(30)
        s.unwatch('w')
        thrown(s)


for who in ('ryu', 'spider_man'):
    from_behind(who)
