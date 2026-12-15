import math
import os
import random
import sys
import time
import pygame as pg


WIDTH = 1100  # ゲームウィンドウの幅
HEIGHT = 650  # ゲームウィンドウの高さ
os.chdir(os.path.dirname(os.path.abspath(__file__)))


def check_bound(obj_rct: pg.Rect) -> tuple[bool, bool]:
    """
    オブジェクトが画面内or画面外を判定し，真理値タプルを返す関数
    引数：こうかとんや爆弾，ビームなどのRect
    戻り値：横方向，縦方向のはみ出し判定結果（画面内：True／画面外：False）
    """
    yoko, tate = True, True
    if obj_rct.left < 0 or WIDTH < obj_rct.right:
        yoko = False
    if obj_rct.top < 0 or HEIGHT < obj_rct.bottom:
        tate = False
    return yoko, tate


def calc_orientation(org: pg.Rect, dst: pg.Rect) -> tuple[float, float]:
    """
    orgから見て，dstがどこにあるかを計算し，方向ベクトルをタプルで返す
    引数1 org：爆弾SurfaceのRect
    引数2 dst：こうかとんSurfaceのRect
    戻り値：orgから見たdstの方向ベクトルを表すタプル
    """
    x_diff, y_diff = dst.centerx-org.centerx, dst.centery-org.centery
    norm = math.sqrt(x_diff**2+y_diff**2)
    if norm == 0:
        return 0.0, 1.0
    return x_diff/norm, y_diff/norm


class Bird(pg.sprite.Sprite):
    """
    ゲームキャラクター（こうかとん）に関するクラス
    """
    HYPER_COST = 100
    delta = {  # 押下キーと移動量の辞書
        pg.K_UP: (0, -1),
        pg.K_DOWN: (0, +1),
        pg.K_LEFT: (-1, 0),
        pg.K_RIGHT: (+1, 0),
    }

    def __init__(self, num: int, xy: tuple[int, int]):
        """
        こうかとん画像Surfaceを生成する
        引数1 num：こうかとん画像ファイル名の番号
        引数2 xy：こうかとん画像の位置座標タプル
        """
        super().__init__()
        img0 = pg.transform.rotozoom(pg.image.load(f"fig/{num}.png"), 0, 0.9)
        img = pg.transform.flip(img0, True, False)  # デフォルトのこうかとん
        self.imgs = {
            (+1, 0): img,  # 右
            (+1, -1): pg.transform.rotozoom(img, 45, 0.9),  # 右上
            (0, -1): pg.transform.rotozoom(img, 90, 0.9),  # 上
            (-1, -1): pg.transform.rotozoom(img0, -45, 0.9),  # 左上
            (-1, 0): img0,  # 左
            (-1, +1): pg.transform.rotozoom(img0, 45, 0.9),  # 左下
            (0, +1): pg.transform.rotozoom(img, -90, 0.9),  # 下
            (+1, +1): pg.transform.rotozoom(img, -45, 0.9),  # 右下
        }
        self.dire = (+1, 0)
        self.image = self.imgs[self.dire]
        self.rect = self.image.get_rect()
        self.rect.center = xy
        self.speed = 10
        self.state = "normal"
        self.hyper_life = 0
        self.hyper_imgs = {dire: pg.transform.laplacian(img) for dire, img in self.imgs.items()}

    def start_hyper(self) -> None:
        """500フレームの間、爆弾に当たっても倒れない状態にする。"""
        self.state = "hyper"
        self.hyper_life = 500

    def change_img(self, num: int, screen: pg.Surface):
        """
        こうかとん画像を切り替え，画面に転送する
        引数1 num：こうかとん画像ファイル名の番号
        引数2 screen：画面Surface
        """
        self.image = pg.transform.rotozoom(pg.image.load(f"fig/{num}.png"), 0, 0.9)
        screen.blit(self.image, self.rect)

    def update(self, key_lst: list[bool], screen: pg.Surface):
        """
        押下キーに応じてこうかとんを移動させる
        引数1 key_lst：押下キーの真理値リスト
        引数2 screen：画面Surface
        """
        sum_mv = [0, 0]
        for k, mv in __class__.delta.items():
            if key_lst[k]:
                sum_mv[0] += mv[0]
                sum_mv[1] += mv[1]
        self.rect.move_ip(self.speed*sum_mv[0], self.speed*sum_mv[1])
        if check_bound(self.rect) != (True, True):
            self.rect.move_ip(-self.speed*sum_mv[0], -self.speed*sum_mv[1])
        if not (sum_mv[0] == 0 and sum_mv[1] == 0):
            self.dire = tuple(sum_mv)
            self.image = self.imgs[self.dire]
        if self.state == "hyper":
            screen.blit(self.hyper_imgs[self.dire], self.rect)
            self.hyper_life -= 1
            if self.hyper_life == 0:
                self.state = "normal"
                self.image = self.imgs[self.dire]
        else:
            screen.blit(self.image, self.rect)


class Bomb(pg.sprite.Sprite):
    """
    爆弾に関するクラス
    """
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255), (0, 255, 255)]

    def __init__(self, emy: "Enemy", bird: Bird):
        """
        爆弾円Surfaceを生成する
        引数1 emy：爆弾を投下する敵機
        引数2 bird：攻撃対象のこうかとん
        """
        super().__init__()
        rad = random.randint(10, 50)  # 爆弾円の半径：10以上50以下の乱数
        self.image = pg.Surface((2*rad, 2*rad))
        color = random.choice(__class__.colors)  # 爆弾円の色：クラス変数からランダム選択
        pg.draw.circle(self.image, color, (rad, rad), rad)
        self.image.set_colorkey((0, 0, 0))
        self.rect = self.image.get_rect()
        # 爆弾を投下するemyから見た攻撃対象のbirdの方向を計算
        self.vx, self.vy = calc_orientation(emy.rect, bird.rect)
        self.rect.centerx = emy.rect.centerx
        self.rect.centery = emy.rect.centery+emy.rect.height//2
        self.speed = 6

    def update(self):
        """
        爆弾を速度ベクトルself.vx, self.vyに基づき移動させる
        引数 screen：画面Surface
        """
        self.rect.move_ip(self.speed*self.vx, self.speed*self.vy)
        if check_bound(self.rect) != (True, True):
            self.kill()


class Beam(pg.sprite.Sprite):
    """
    ビームに関するクラス
    """
    original = pg.image.load("fig/beam.png")

    def __init__(self, bird: Bird, angle0: float = 0.0) -> None:
        """
        ビーム画像Surfaceを生成する
        引数 bird：ビームを放つこうかとん
        引数 angle0：正面から反時計回りにずらす角度（度）
        """
        super().__init__()
        vx, vy = bird.dire
        angle = math.degrees(math.atan2(-vy, vx)) + angle0
        self.image = pg.transform.rotozoom(self.original, angle, 1.0)
        self.mask = pg.mask.from_surface(self.image)
        self.vx = math.cos(math.radians(angle))
        self.vy = -math.sin(math.radians(angle))
        self.rect = self.image.get_rect()
        self.rect.centery = bird.rect.centery+bird.rect.height*self.vy
        self.rect.centerx = bird.rect.centerx+bird.rect.width*self.vx
        self.position = pg.Vector2(self.rect.center)
        self.speed = 10

    def update(self) -> None:
        """斜めの移動量は小数で蓄え、描画位置だけを整数にする。"""
        self.position.x += self.speed * self.vx
        self.position.y += self.speed * self.vy
        self.rect.center = round(self.position.x), round(self.position.y)
        if check_bound(self.rect) != (True, True):
            self.kill()


class NeoBeam:
    """こうかとんの向きを中心に、扇状の弾幕を作る。"""

    def __init__(self, bird: Bird, num: int) -> None:
        """発射するこうかとんと、一度に発射するビーム数を受け取る。"""
        self.bird = bird
        self.num = num

    def gen_beams(self) -> list[Beam]:
        """正面の1本、または両端が±50度になる等間隔のビームを返す。"""
        if self.num == 1:
            return [Beam(self.bird)]
        step = 100 / (self.num - 1)
        return [Beam(self.bird, -50 + i * step) for i in range(self.num)]


class Explosion(pg.sprite.Sprite):
    """
    爆発に関するクラス
    """
    def __init__(self, obj: "Bomb|Enemy", life: int):
        """
        爆弾が爆発するエフェクトを生成する
        引数1 obj：爆発するBombまたは敵機インスタンス
        引数2 life：爆発時間
        """
        super().__init__()
        img = pg.image.load(f"fig/explosion.gif")
        self.imgs = [img, pg.transform.flip(img, 1, 1)]
        self.image = self.imgs[0]
        self.rect = self.image.get_rect(center=obj.rect.center)
        self.life = life

    def update(self):
        """
        爆発時間を1減算した爆発経過時間_lifeに応じて爆発画像を切り替えることで
        爆発エフェクトを表現する
        """
        self.life -= 1
        self.image = self.imgs[self.life//10%2]
        if self.life < 0:
            self.kill()


class Enemy(pg.sprite.Sprite):
    """
    敵機に関するクラス
    """
    imgs = [pg.image.load(f"fig/alien{i}.png") for i in range(1, 4)]

    def __init__(self):
        super().__init__()
        self.image = pg.transform.rotozoom(random.choice(__class__.imgs), 0, 0.8)
        self.rect = self.image.get_rect()
        self.rect.center = random.randint(0, WIDTH), 0
        self.vx, self.vy = 0, +6
        self.bound = random.randint(50, HEIGHT//2)  # 停止位置
        self.state = "down"  # 降下状態or停止状態
        self.interval = random.randint(50, 300)  # 爆弾投下インターバル

    def update(self):
        """
        敵機を速度ベクトルself.vyに基づき移動（降下）させる
        ランダムに決めた停止位置_boundまで降下したら，_stateを停止状態に変更する
        引数 screen：画面Surface
        """
        if self.rect.centery > self.bound:
            self.vy = 0
            self.state = "stop"
        self.rect.move_ip(self.vx, self.vy)


class Score:
    """
    打ち落とした爆弾，敵機の数をスコアとして表示するクラス
    爆弾：1点
    敵機：10点
    """
    def __init__(self):
        self.font = pg.font.Font(None, 50)
        self.color = (0, 0, 255)
        self.value = 0
        self.image = self.font.render(f"Score: {self.value}", 0, self.color)
        self.rect = self.image.get_rect()
        self.rect.center = 100, HEIGHT-50

    def update(self, screen: pg.Surface):
        self.image = self.font.render(f"Score: {self.value}", 0, self.color)
        screen.blit(self.image, self.rect)

#演習課題1
class Life:
    """
    残機数（ライフ）を画面右下にハートで表示するクラス
    """
    def __init__(self, num: int = 3):
        self.num = num
        self.image = pg.Surface((40, 40))
        points = [
            (16 * math.sin(t / 100) ** 3 + 20,-(13 * math.cos(t / 100) - 5 * math.cos(2 * t / 100)- 2 * math.cos(3 * t / 100) - math.cos(4 * t / 100)) + 20,)
            for t in range(0, 628)]
        pg.draw.polygon(self.image, (255, 0, 0), points)
        self.image.set_colorkey((0, 0, 0))

    def update(self, screen: pg.Surface):
        for i in range(self.num):
            rect = self.image.get_rect()
            rect.center = (WIDTH - 50 - i * 50, HEIGHT - 50)
            screen.blit(self.image, rect)


class Shield(pg.sprite.Sprite):
    """
    防御壁のクラス
    """
    def __init__(self, bird: Bird, life: int) -> None:
        """こうかとんの前方に、指定フレーム数だけ有効な防御壁を作る。"""
        super().__init__()
        # 幅20、高さがこうかとんの2倍の青い矩形を描画する
        self.image = pg.Surface((20, bird.rect.height * 2), pg.SRCALPHA)
        self.image.fill((0, 0, 255))

        # こうかとんの向きから角度を求める
        vx, vy = bird.dire
        angle = math.degrees(math.atan2(-vy, vx))

        # 斜めの壁では、回転でできた透明な四隅を当たり判定から除く。
        self.image = pg.transform.rotate(self.image, angle)
        self.mask = pg.mask.from_surface(self.image)

        # 斜めでも、こうかとんの中心から約1体分だけ前に置く。
        direction = pg.Vector2(vx, vy).normalize()
        self.rect = self.image.get_rect(center=(
            bird.rect.centerx + round(direction.x * bird.rect.width),
            bird.rect.centery + round(direction.y * bird.rect.height),
        ))

        self.life = life

    def update(self) -> None:
        """最後のフレームの描画後に防御壁を消す。"""
        self.life -= 1
        if self.life <= 0:
            self.kill()


class Gravity(pg.sprite.Sprite):
    """
    重力場に関するクラス
    """
    def __init__(self, life: int) -> None:
        """画面全体を覆う半透明の黒い重力場を作る。"""
        super().__init__()
        self.image = pg.Surface(pg.display.get_surface().get_size())
        self.image.fill((0, 0, 0))
        self.image.set_alpha(180)
        self.rect = self.image.get_rect()
        self.life = life

    def update(self) -> None:
        """描画前に残り時間を減らし、指定フレーム数を過ぎたら消す。"""
        self.life -= 1
        if self.life < 0:
            self.kill()


def main():
    pg.display.set_caption("真！こうかとん無双")
    screen = pg.display.set_mode((WIDTH, HEIGHT))
    bg_img = pg.image.load(f"fig/pg_bg.jpg")
    score = Score()
    life = Life(3)#ここにライフ残量3つ分を追加

    bird = Bird(3, (900, 400))
    bombs = pg.sprite.Group()
    beams = pg.sprite.Group()
    exps = pg.sprite.Group()
    emys = pg.sprite.Group()
    shields = pg.sprite.Group()
    gras = pg.sprite.Group()  # 重力場グループ

    tmr = 0
    clock = pg.time.Clock()
    while True:
        key_lst = pg.key.get_pressed()
        for event in pg.event.get():
            if event.type == pg.QUIT:
                return 0
            if event.type == pg.KEYDOWN and event.key == pg.K_SPACE:
                if event.mod & pg.KMOD_LSHIFT:
                    beams.add(NeoBeam(bird, 5).gen_beams())
                else:
                    beams.add(Beam(bird))
            if (event.type == pg.KEYDOWN and event.key == pg.K_RSHIFT
                    and score.value > Bird.HYPER_COST):
                bird.start_hyper()
                score.value -= Bird.HYPER_COST
            if event.type == pg.KEYDOWN and event.key == pg.K_s:
                if score.value > 50 and len(shields) == 0:
                    shields.add(Shield(bird, 400))
                    score.value -= 50
            # 重力場の発動
            if event.type == pg.KEYDOWN and event.key == pg.K_RETURN:
                if score.value > 200:
                    gras.add(Gravity(400))
                    score.value -= 200

        screen.blit(bg_img, [0, 0])

        # 重力場の更新と描画
        gras.update()
        gras.draw(screen)

        if tmr%200 == 0:  # 200フレームに1回，敵機を出現させる
            emys.add(Enemy())

        for emy in emys:
            if emy.state == "stop" and tmr%emy.interval == 0:
                # 敵機が停止状態に入ったら，intervalに応じて爆弾投下
                bombs.add(Bomb(emy, bird))

        # 重力場と敵機の衝突判定
        for emy in pg.sprite.groupcollide(emys, gras, True, False):
            exps.add(Explosion(emy, 100))

        # 重力場と爆弾の衝突判定
        for bomb in pg.sprite.groupcollide(bombs, gras, True, False):
            exps.add(Explosion(bomb, 50))

        # 斜めのビームの透明な余白では命中させない。
        for emy in pg.sprite.groupcollide(emys, beams, True, True, pg.sprite.collide_mask):
            exps.add(Explosion(emy, 100))  # 爆発エフェクト
            score.value += 10  # 10点アップ
            bird.change_img(6, screen)  # こうかとん喜びエフェクト

        for bomb in pg.sprite.groupcollide(bombs, beams, True, True, pg.sprite.collide_mask):
            exps.add(Explosion(bomb, 50))  # 爆発エフェクト
            score.value += 1  # 1点アップ

        # 防御壁で受け止めた爆弾を、こうかとんの被弾判定より先に取り除く。
        for bomb in pg.sprite.groupcollide(bombs, shields, True, False, pg.sprite.collide_mask):
            exps.add(Explosion(bomb, 50))
            score.value += 1

        for bomb in pg.sprite.spritecollide(bird, bombs, True):  # こうかとんと衝突した爆弾リスト
            if bird.state == "hyper":
                exps.add(Explosion(bomb, 50))
                score.value += 1
                continue
            life.num -= 1
            if life.num <= 0:
                bird.change_img(8, screen)  # こうかとん悲しみエフェクト
                score.update(screen)
                pg.display.update()
                time.sleep(2)
                return

        bird.update(key_lst, screen)
        beams.update()
        beams.draw(screen)
        emys.update()
        emys.draw(screen)
        bombs.update()
        bombs.draw(screen)
        exps.update()
        exps.draw(screen)
        shields.draw(screen)
        shields.update()
        score.update(screen)
        life.update(screen)
        pg.display.update()
        tmr += 1
        clock.tick(50)


if __name__ == "__main__":
    pg.init()
    main()
    pg.quit()
    sys.exit()