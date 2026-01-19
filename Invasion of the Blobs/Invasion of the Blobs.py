# Dilraj Kingra UCID: 30196457
# Description:
# This is arcade game called Invasion of the Blobs.py which has been modified to use a custom
# external controller i.e the PiPad which sends joystick and button state over Uart in real time

#! /usr/bin/env python

# 2017-09-19 - modified by JE Boyd for python3

import serial
import pygame, os, random
from pygame.locals import *

random.seed()
WORLD = Rect(0, 0, 480, 550)

def load_image(filename):
    img = pygame.image.load(os.path.join("data", filename))
    img.set_colorkey((0, 0, 0), RLEACCEL)
    return img.convert()


def load_sound(filename, volume=0.2):
    snd = pygame.mixer.Sound(os.path.join("data", filename))
    snd.set_volume(volume)
    return snd


def load_highscore():
    f = os.path.expanduser("~/.invasionoftheblobs")
    if os.path.exists(f):
        hs = open(os.path.expanduser("~/.invasionoftheblobs"), "r").read()
        return int(hs)
    else:
        hs = open(os.path.expanduser("~/.invasionoftheblobs"), "w").write(str(0))
        return 0
    
def save_highscore(score):
    open(os.path.expanduser("~/.invasionoftheblobs"), "w").write(str(score))

# PiPad class
class PiPad:
    def __init__(self, port='/dev/ttyUSB1', baudrate=115200):
        # open a serial connection to the PiPad device via UART
        # the timeout is 0, meaning non-blocking read (returns immediately)
        self.ser = serial.Serial(port, baudrate, timeout=0)

        # initialize controller state with default values
        # joystick centered, all buttons unpressed
        self.state = {
            # joystick X-axis value
            "joy_x": 512,
            # joystick Y-axis value (same range)
            "joy_y": 512,
            # joystick button
            "joy_but": 0,
            # A button
            "A": 0,
            # B button
            "B": 0,
            # X button
            "X": 0,
            # Y button
            "Y": 0,
            # Select button
            "Select": 0,
            # Start button
            "Start": 0 
        }
        # used to store partial UART data until a full line is received
        self._buffer = ""

    def update(self):
        """
        This reads from the UART, looks for complete lines of data,
        and updates the internal state if a valid line is received.
        Each line should be a dictionary string (e.g., "{'A': 1, 'joy_x': 400, ...}").
        """
        try:
            # read up to 1024 bytes from UART
            data = self.ser.read(1024)
            if data:
                # convert byte data into a string
                text = data.decode()
                # append new text to the existing buffer
                self._buffer += text    
                # split buffer into lines
                lines = self._buffer.split('\n')
                # keep the last (incomplete) line in the buffer  
                self._buffer = lines.pop()    
                for line in lines:
                    # remove any extra whitespace or newline characters
                    line = line.strip()  
                    if line:
                        try:
                            # evalute string as python string and return result
                            new_state = eval(line)
                            if isinstance(new_state, dict):
                                # replace the current input state
                                self.state = new_state       
                        except Exception:
                            # silently skip malformed lines that can't be evaluated
                            pass
        except Exception:
            # if there's an error reading from UART or decoding, reset buffer to avoid leftover junk
            self._buffer = ""

# create a global instance of PiPad using the specified serial port and baud rate
pipad = PiPad(port='/dev/ttyUSB1', baudrate=115200)

class Ship(pygame.sprite.Sprite):

    def __init__(self):

        pygame.sprite.Sprite.__init__(self, self.containers)
        self.image = self.images[0]
        self.rect = self.image.get_rect(center = (240, 520))
        self.reload_timer = 0
        self.reload_time  = 10
        self.shoot_sound  = load_sound("laser.wav")
        self.level = 1
        self.heat = 0
        self.overheated = False
        self.poweredup = False
        self.powertimer = 0
        self.frame = 0

    def update(self):
        global pipad
        # reads the current state of the pipad
        state = pipad.state
        # Invert X axis so that pushing right gives a larger value.
        invert_x = 1023 - state["joy_x"]
        # Use invert_x to control horizontal movement.
        if invert_x < 450:
            # moves the ship left
            self.rect.move_ip(-5, 0)
        elif invert_x > 600:
            # moves the ship right
            self.rect.move_ip(5, 0)
        # controls the ships rate of fire
        self.reload_timer += 1

        # Button A fires bullets but only when the gun is not overheated
        if state.get("A", 0) and not self.overheated:
            # firing the ships gun builds up heat
            self.heat += 0.75
            if self.reload_timer >= self.reload_time:
                # timer gets reset after firing
                self.reload_timer = 0
                # fires bullet in straight line
                Shot(self.rect.midtop)
                # if ship gets powered up do the following
                if self.poweredup:
                    # fire additional spread shots when the in powered up mode
                    Shot(self.rect.midtop, 1)
                    Shot(self.rect.midtop, -1)
                # plays sound when firing
                self.shoot_sound.play()
        else:
            # not firing cools down the ships gun
            if self.heat > 0:
                self.heat -= 1
        # controls how long the ship is in its powered up form
        if self.poweredup:
            self.powertimer -= 1
            if self.powertimer <= 0:
                # powered up form expires
                self.poweredup = False
        # controls what happens when your ship's gun overheats
        # if heat exceeds threshold prevent firing
        if self.heat >= 100:
            self.overheated = True
        # when in overheated state begin cooling the ships gun
        if self.overheated:
            self.heat -= 1
            if self.heat <= 0:
                #you can fire the ship's gun again now
                self.overheated = False
        self.frame += 1
        self.image = self.images[self.frame // 2 % 2]
        self.rect.clamp_ip(WORLD)


    def kill(self):
        pygame.sprite.Sprite.kill(self)
        self.die_sound.play()
        for i in range(15):
            Particle(self.rect.center)


class Shot(pygame.sprite.Sprite):

    def __init__(self, pos, xspeed = 0):

        pygame.sprite.Sprite.__init__(self, self.containers)
        self.rect = self.image.get_rect(midbottom = pos)
        self.xspeed = xspeed

    def update(self):
        self.rect.move_ip(self.xspeed, -10)
        if not WORLD.contains(self.rect):
            self.kill()



class Star(pygame.sprite.Sprite):

    def __init__(self):

        pygame.sprite.Sprite.__init__(self, self.containers)
        self.image = pygame.Surface((2, 2))
        #self.rect = self.image.get_rect(center = (random.randrange(480), random.randrange(600)))
        self.rect = self.image.get_rect(center = (random.randrange(733), random.randrange(600)))
        self.speed = random.randrange(5, 15)
        self.color = (50+ self.speed*12, 50+ self.speed*12, 50+ self.speed*12)
        self.image.fill(self.color)

    def update(self):
        self.rect.move_ip(0, self.speed)
        if self.rect.top >= 600:
            self.rect.top = 0
        

class Blob(pygame.sprite.Sprite):

    def __init__(self, pos, formation):

        pygame.sprite.Sprite.__init__(self, self.containers)
        self.image = self.images[0]
        self.rect = self.image.get_rect(center = pos)
        self.formation = formation
        self.frame = 0
        self.yspeed = random.randrange(1, 6)

    def update(self):
        if self.formation == 1:
            self.rect.move_ip(0, self.yspeed)
        if self.formation == 2:
            self.rect.move_ip(-2, self.yspeed)
        if self.formation == 3:
            self.rect.move_ip(2, self.yspeed)
        if self.formation == 4:
            self.rect.move_ip(-1, self.yspeed)
        if self.formation == 5:
            self.rect.move_ip(1, self.yspeed)

        if self.rect.top >= 600:
            pygame.sprite.Sprite.kill(self)
        if self.rect.left <= -100:
            pygame.sprite.Sprite.kill(self)
        if self.rect.right >= 580:
            pygame.sprite.Sprite.kill(self)

        self.frame += 1
        self.image = self.images[self.frame//2%len(self.images)]

    def kill(self):
        pygame.sprite.Sprite.kill(self)
        self.die_sound.play()
        for i in range(7):
            Particle(self.rect.center)


class Asteroid(pygame.sprite.Sprite):

    def __init__(self, pos=None, size=1):

        pygame.sprite.Sprite.__init__(self, self.containers)
        self._image = self.image
        if not pos:
            pos = (random.randrange(20, 400), 0)
        self.rect = self.image.get_rect(center = pos)
        self.angle = 0
        self.vx = random.randrange(-3, 3)
        self.vy = random.randrange(1, 5)
        self.size = size
        if self.size == 2:
            self.image = self.image2
            self._image = self.image

    def update(self):
        self.rotate()
        self.angle += 5
        self.rect.move_ip(self.vx, self.vy)

        if self.rect.top >= 600:
            pygame.sprite.Sprite.kill(self)
        if self.rect.left <= -100:
            pygame.sprite.Sprite.kill(self)
        if self.rect.right >= 580:
            pygame.sprite.Sprite.kill(self)

    def kill(self):
        pygame.sprite.Sprite.kill(self)
        if self.size == 1:
            Asteroid(self.rect.center, 2)
            Asteroid(self.rect.center, 2)
            Asteroid(self.rect.center, 2)

    def rotate(self):
        center = self.rect.center
        self.image = pygame.transform.rotate(self._image, self.angle)
        self.rect = self.image.get_rect()
        self.rect.center = center


class Boss(pygame.sprite.Sprite):

    def __init__(self):

        pygame.sprite.Sprite.__init__(self, self.containers)
        self.images = []
        for img in Blob.images:
            self.images.append(pygame.transform.scale(img, (160, 160)))
        self.image = self.images[0]
        self.rect = self.image.get_rect(center = (240, 100))
        self.frame = 0
        self.hp = 50
        self.oy = self.rect.y
        self.ys = 2

    def kill(self):
        if self.alive():
            self.hp -= 1
            if self.hp <= 0:
                pygame.sprite.Sprite.kill(self)
                for i in range(150):
                    Particle(self.rect.center)

    def update(self):
        self.frame += 1
        self.image = self.images[self.frame//10%len(self.images)]
        if not random.randrange(10):
            Blob(self.rect.center, random.randrange(1, 6))
        self.rect.move_ip(0, self.ys)
        if self.rect.y > self.oy + 220:
            self.ys = -self.ys
        if self.rect.y < self.oy:
            self.ys = -self.ys


class Particle(pygame.sprite.Sprite):

    def __init__(self, pos):

        pygame.sprite.Sprite.__init__(self, self.containers)
        self.rect = self.image.get_rect(center=pos)

        self.vx = random.randrange(-10, 10)
        self.vy = random.randrange(-10, 10)

        self.alpha = 255

    def update(self):
        self.rect.move_ip(self.vx, self.vy)
        self.alpha -= 10
        if self.alpha <= 0:
            self.kill()


class Powerup(pygame.sprite.Sprite):

    def __init__(self):

        pygame.sprite.Sprite.__init__(self, self.containers)
        self.rect = self.image.get_rect(center = (random.randrange(20, 460), 0))

    def update(self):
        self.rect.move_ip(0, 3)
        if self.rect.top >= 600:
            self.kill()

class Message(pygame.sprite.Sprite):

    def __init__(self, message):

        pygame.sprite.Sprite.__init__(self, self.containers)
        self.font = pygame.font.Font(os.path.join("data", "font.ttf"), 32)
        self.image = self.font.render(message, 1, (0, 255, 0))
        self.rect = self.image.get_rect(center = (240, 100))
        self.life = 100
 
    def update(self):
        self.life -= 1
        if self.life <= 0:
            self.kill()


def formation1(num=3):
    for i in range(num):
        Blob((240, -i*32), 1) 

def formation2(num=3):
    for i in range(num):
        Blob((10 - i*32, -i*32), 3)

def formation3(num=3):
    for i in range(num):
        Blob((480+i*32, -i*32), 2)

def formation4(num=3):
    for i in range(num):
        Blob((120, -i*32), 1)

def formation5(num=3):
    for i in range(num):
        Blob((360, -i*32), 1)

def formation6(num=3):
    for i in range(num):
        Blob((120 - i*16, -i*32), 5)

def formation7(num=3):
    for i in range(num):
        Blob((360+i*16, -i*32), 4)


def playLevels(game):
    level = game.level
    if not game.blobs:
        game.level += 0.1
        lvl = game.level
        if game.level > 6.0:
            game.boss = Boss()
            return
        else:
            for i in range(int(lvl)):
                f = random.choice([formation1, formation2, formation3, formation4, formation5, formation6, formation7])
                f()


class Game:

    def __init__(self):

        pygame.display.set_caption("Invasion of the Blobs - Ludum Dare 10.5 - PyMike's Entry")
        self.screen = pygame.display.set_mode((480, 550), HWSURFACE|DOUBLEBUF)

        Ship.images = [load_image("ship1.bmp"), load_image("ship2.bmp")]
        Shot.image  = load_image("shot.bmp")
        Powerup.image  = load_image("powerup.bmp")
        Blob.images = [load_image("slime1.bmp"), load_image("slime2.bmp"), load_image("slime3.bmp"), load_image("slime4.bmp"), load_image("slime5.bmp"), load_image("slime6.bmp"), load_image("slime7.bmp"), load_image("slime8.bmp")]
        Asteroid.image = load_image("asteroid1.bmp")
        Asteroid.image2 = load_image("asteroid2.bmp")
        Particle.image = load_image("particle.bmp")
        Ship.die_sound = load_sound("explosion.wav", 0.3)
        Blob.die_sound = load_sound("explosion.wav", 0.3)

        self.all = pygame.sprite.RenderUpdates()
        self.bg  = pygame.sprite.RenderUpdates()
        self.blobs = pygame.sprite.Group()
        self.shots = pygame.sprite.Group()
        self.particles = pygame.sprite.Group()
        self.powerups = pygame.sprite.Group()
        self.asteroids = pygame.sprite.Group()

        Ship.containers = self.all
        Shot.containers = self.all, self.shots
        Blob.containers = self.all, self.blobs
        Asteroid.containers = self.all, self.asteroids
        Particle.containers = self.all, self.particles
        Powerup.containers = self.all, self.powerups
        Message.containers = self.all
        Boss.containers = self.all
        Star.containers = self.bg

        for i in range(60):
            Star()

        self.ship = Ship()
        self.clock = pygame.time.Clock()
        self.font  = pygame.font.Font(os.path.join("data", "font.ttf"), 16)
        self.bigfont  = pygame.font.Font(os.path.join("data", "font.ttf"), 40)
        self.hugefont  = pygame.font.Font(os.path.join("data", "font.ttf"), 80)
        self.paused = False
        self.level = 1
        self.score = 0
        self.lives = 5
        self.boss = Boss()
        self.highscore = load_highscore()
        self.gamewon = False

    def pauseLoop(self):
        # if start button is pressed pause the game
        while pipad.state.get("Start", 0):
            self.clock.tick(60)
            pipad.update()
            # if B button is pressed during pause exit to main menu
            if pipad.state.get("B", 0):
                # unpause the game and return to main menu
                self.paused = False
                return "menu"
        
        # wait for the Start button to be pressed again to resume.
        while not pipad.state.get("Start", 0):
            self.clock.tick(60)
            pipad.update()
            # if B button is pressed return to menu
            if pipad.state.get("B", 0):
                # exit paused state and return to main menu
                self.paused = False
                return "menu"


    def menuLoop(self):
        # Defualt selcet menu option set to 1
        option = 1

        pygame.mixer.music.load(os.path.join("data", "loop.ogg"))
        pygame.mixer.music.play(-1)
        
        # Main menu loop runs until selection is made
        while True:
            self.bg.update()
            self.clock.tick(60)
            # update pipad state
            pipad.update()
            # store current pipad state for specific frame
            state = pipad.state

            # use the joystick's Y axis to set the menu option.
            # push joy stick upwards
            if state["joy_y"] < 450:
                option = 2
            # push joystich downwards
            elif state["joy_y"] > 550:
                option = 1

            # confirm selection using A button
            if state.get("A", 0):
                if option == 1:
                    # start the game loop
                    self.gameLoop()
                elif option == 2:
                    # exit the game
                    pygame.quit()
                    return
            # confirm selection using Select button    
            if state.get("Select", 0):
                if option == 1:
                    # start the game loop
                    self.gameLoop()
                elif option == 2:
                    # exit the game
                    pygame.quit()
                    return

            self.screen.fill((0, 0, 0))
            self.bg.draw(self.screen)
            ren = self.hugefont.render("Invasion", 1, (0, 255, 0))
            self.screen.blit(ren, (240-ren.get_width()//2, 50))                
            ren = self.bigfont.render("of the Blobs", 1, (0, 255, 0))
            self.screen.blit(ren, (240-ren.get_width()//2, 120))  
            ren = self.font.render("PyMike's Entry for Ludum Dare 10.5", 1, (0, 255, 0))
            self.screen.blit(ren, (240-ren.get_width()//2, 220))   
            ren = self.font.render("Copyright (C) 2008", 1, (0, 255, 0))
            self.screen.blit(ren, (240-ren.get_width()//2, 240))
            ren = self.bigfont.render("New Game", 1, (0, 255, 0))
            self.screen.blit(ren, (240-ren.get_width()//2, 360))  
            ren = self.bigfont.render("Quit Game", 1, (0, 255, 0))
            self.screen.blit(ren, (240-ren.get_width()//2, 400))
            if option == 1:
                ren = self.bigfont.render("> New Game <", 1, (255, 255, 255))
                self.screen.blit(ren, (240-ren.get_width()//2, 360)) 
            if option == 2:
                ren = self.bigfont.render("> Quit Game <", 1, (255, 255, 255))
                self.screen.blit(ren, (240-ren.get_width()//2, 400)) 
            pygame.display.flip()


    def gameLoop(self):
        # game parameters for a new game.
        # game begins in unpaused state
        self.paused = False
        # player starts at level 1
        self.level = 1
        # player starts with a score of 0
        self.score = 0
        # player had 5 total lives
        self.lives = 5
        # player starts the game not having won yet
        self.gamewon = False
        
        # clear sprites
        for s in self.all.sprites():
            pygame.sprite.Sprite.kill(s)

        # initialize and setup level data    
        playLevels(self)
        self.highscore = load_highscore()

        # reset previous Start button state for edge detection.
        self.prev_start_state = False

        # main game loop
        while True:
            self.clock.tick(60)
            self.all.update()
            self.bg.update()
            # pipad state is updated
            pipad.update()
            # pipad state is stored for current frame
            current_state = pipad.state

            # detect new press of the Start button
            # get Start button state as boolean value
            current_start_state = bool(current_state.get("Start", 0))
            if current_start_state and not self.prev_start_state:
                # flag game as paused
                self.paused = True
                # enter pause menu
                self.pauseLoop()
            self.prev_start_state = current_start_state

            # if B button pressed during gameplay then exit to main menu
            if current_state.get("B", 0):
                return

            if not random.randrange(1000) and not self.ship.poweredup and not self.powerups and not self.gamewon:
                Powerup()
            if pygame.sprite.groupcollide(self.shots, self.blobs, 1, 1):
                self.score += 25
            if pygame.sprite.groupcollide(self.shots, self.asteroids, 1, 1):
                self.score += 75
            for blob in pygame.sprite.spritecollide(self.ship, self.blobs, 0):
                if self.ship.alive():
                    blob.kill()
                    self.lives -= 1
                    self.ship.kill()
                    for b in self.blobs:
                        b.kill()
                    if self.level < 6:
                        self.level -= 0.1
            for p in pygame.sprite.spritecollide(self.ship, self.powerups, 0):
                if self.ship.alive():
                    p.kill()
                    self.ship.poweredup = True
                    self.ship.powertimer = 500
                    Message("Power up!")
            for shot in pygame.sprite.spritecollide(self.boss, self.shots, 0):
                self.boss.kill()
                if self.boss.alive():
                    shot.kill()
            if not self.ship.alive() and self.lives > 0 and not self.particles and not self.gamewon:
                self.ship = Ship()
            if not self.boss.alive() and self.level >= 6:
                self.gamewon = True
            if not self.boss.alive() and not self.gamewon:
                playLevels(self)
            if self.score > self.highscore:
                self.highscore = self.score
                save_highscore(self.highscore)
            self.screen.fill((0, 0, 0))
            self.bg.draw(self.screen)
            self.all.draw(self.screen)
            ren = self.font.render("Score: %06d" % self.score, 1, (0, 255, 0))
            self.screen.blit(ren, (10, 10))
            ren = self.font.render("Lives: %d" % self.lives, 1, (0, 255, 0))
            self.screen.blit(ren, (220, 10))
            ren = self.font.render("Level: %d" % self.level, 1, (0, 255, 0))
            self.screen.blit(ren, (400, 10))
            pygame.draw.rect(self.screen, (0, 155+self.ship.heat, 0), (360, 30, self.ship.heat, 5))
            pygame.draw.rect(self.screen, (0, 255, 0), (360, 30, 100, 5), 1)
            ren = self.font.render("High: %06d" % self.highscore, 1, (0, 255, 0))
            self.screen.blit(ren, (10, 30))
            if self.boss.alive():
                pygame.draw.rect(self.screen, (0, 255, 0), (190, self.boss.rect.bottom+20, self.boss.hp*2, 5))
                pygame.draw.rect(self.screen, (0, 255, 0), (190, self.boss.rect.bottom+20, 100, 5), 1)
            if self.ship.overheated:
                ren = self.font.render("Cooling gun...", 1, (0, 255, 0))
                self.screen.blit(ren, (240-ren.get_width()//2, 275-ren.get_height()//2))
            if self.gamewon:
                for s in self.blobs:
                    pygame.sprite.Sprite.kill(s)
                pygame.sprite.Sprite.kill(self.ship)
                ren = self.bigfont.render("Congratulations!", 1, (0, 255, 0))
                self.screen.blit(ren, (240-ren.get_width()//2, 275-ren.get_height()//2))
                ren = self.font.render("You saved the galaxy!", 1, (0, 255, 0))
                self.screen.blit(ren, (240-ren.get_width()//2, 300-ren.get_height()//2))
            if self.lives <= 0:
                ren = self.bigfont.render("Game Over!", 1, (0, 255, 0))
                self.screen.blit(ren, (240-ren.get_width()//2, 275-ren.get_height()//2))
            pygame.display.flip()


def run():
    pygame.init()
    game = Game()
    game.menuLoop()


if __name__ == "__main__":
    run()