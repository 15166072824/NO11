import pygame
import random
import json
import os
import math
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional, Any
from enum import Enum
from collections import deque

pygame.init()
pygame.mixer.init()

SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
GRID_WIDTH = 10
GRID_HEIGHT = 20
GRID_VISIBLE_HEIGHT = 20
BLOCK_SIZE = 30
GRID_OFFSET_X = (SCREEN_WIDTH - GRID_WIDTH * BLOCK_SIZE) // 2
GRID_OFFSET_Y = (SCREEN_HEIGHT - GRID_VISIBLE_HEIGHT * BLOCK_SIZE) // 2

COLORS = {
    'I': (0, 255, 255),
    'O': (255, 255, 0),
    'T': (128, 0, 128),
    'S': (0, 255, 0),
    'Z': (255, 0, 0),
    'J': (0, 0, 255),
    'L': (255, 165, 0),
    'EMPTY': (30, 30, 30),
    'GRID_LINE': (50, 50, 50),
    'GHOST': (100, 100, 100),
    'TEXT': (255, 255, 255),
    'HIGHLIGHT': (255, 255, 255),
}

TETROMINO_SHAPES = {
    'I': [
        [(0, 0), (1, 0), (2, 0), (3, 0)],
        [(2, -1), (2, 0), (2, 1), (2, 2)],
        [(0, 1), (1, 1), (2, 1), (3, 1)],
        [(1, -1), (1, 0), (1, 1), (1, 2)],
    ],
    'O': [
        [(1, 0), (2, 0), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (2, 1)],
    ],
    'T': [
        [(1, 0), (0, 1), (1, 1), (2, 1)],
        [(1, 0), (1, 1), (2, 1), (1, 2)],
        [(0, 1), (1, 1), (2, 1), (1, 2)],
        [(1, 0), (0, 1), (1, 1), (1, 2)],
    ],
    'S': [
        [(1, 0), (2, 0), (0, 1), (1, 1)],
        [(1, 0), (1, 1), (2, 1), (2, 2)],
        [(1, 1), (2, 1), (0, 2), (1, 2)],
        [(0, 0), (0, 1), (1, 1), (1, 2)],
    ],
    'Z': [
        [(0, 0), (1, 0), (1, 1), (2, 1)],
        [(2, 0), (1, 1), (2, 1), (1, 2)],
        [(0, 1), (1, 1), (1, 2), (2, 2)],
        [(1, 0), (0, 1), (1, 1), (0, 2)],
    ],
    'J': [
        [(0, 0), (0, 1), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (1, 2)],
        [(0, 1), (1, 1), (2, 1), (2, 2)],
        [(1, 0), (1, 1), (0, 2), (1, 2)],
    ],
    'L': [
        [(2, 0), (0, 1), (1, 1), (2, 1)],
        [(1, 0), (1, 1), (1, 2), (2, 2)],
        [(0, 1), (1, 1), (2, 1), (0, 2)],
        [(0, 0), (1, 0), (1, 1), (1, 2)],
    ],
}

WALL_KICKS = {
    'JLSTZ': {
        (0, 1): [(0, 0), (-1, 0), (-1, 1), (0, -2), (-1, -2)],
        (1, 0): [(0, 0), (1, 0), (1, -1), (0, 2), (1, 2)],
        (1, 2): [(0, 0), (1, 0), (1, -1), (0, 2), (1, 2)],
        (2, 1): [(0, 0), (-1, 0), (-1, 1), (0, -2), (-1, -2)],
        (2, 3): [(0, 0), (1, 0), (1, 1), (0, -2), (1, -2)],
        (3, 2): [(0, 0), (-1, 0), (-1, -1), (0, 2), (-1, 2)],
        (3, 0): [(0, 0), (-1, 0), (-1, -1), (0, 2), (-1, 2)],
        (0, 3): [(0, 0), (1, 0), (1, 1), (0, -2), (1, -2)],
    },
    'I': {
        (0, 1): [(0, 0), (-2, 0), (1, 0), (-2, -1), (1, 2)],
        (1, 0): [(0, 0), (2, 0), (-1, 0), (2, 1), (-1, -2)],
        (1, 2): [(0, 0), (-1, 0), (2, 0), (-1, 2), (2, -1)],
        (2, 1): [(0, 0), (1, 0), (-2, 0), (1, -2), (-2, 1)],
        (2, 3): [(0, 0), (2, 0), (-1, 0), (2, 1), (-1, -2)],
        (3, 2): [(0, 0), (-2, 0), (1, 0), (-2, -1), (1, 2)],
        (3, 0): [(0, 0), (1, 0), (-2, 0), (1, -2), (-2, 1)],
        (0, 3): [(0, 0), (-1, 0), (2, 0), (-1, 2), (2, -1)],
    },
}

DEFAULT_KEYS = {
    'left': pygame.K_LEFT,
    'right': pygame.K_RIGHT,
    'soft_drop': pygame.K_DOWN,
    'hard_drop': pygame.K_SPACE,
    'rotate_cw': pygame.K_UP,
    'rotate_ccw': pygame.K_z,
    'hold': pygame.K_c,
    'pause': pygame.K_ESCAPE,
}

SAVE_FILE = 'tetris_save.json'

class GameState(Enum):
    MENU = 1
    PLAYING = 2
    PAUSED = 3
    GAME_OVER = 4
    SETTINGS = 5
    KEY_CONFIG = 6

class PowerUpType(Enum):
    CLEAR_LINE = 1
    SLOW_DOWN = 2
    BOMB = 3
    SHIELD = 4

@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: Tuple[int, int, int]
    life: float
    max_life: float
    size: float

@dataclass
class ClearAnimation:
    lines: List[int]
    progress: float
    duration: float = 0.5

class Tetromino:
    def __init__(self, shape_type: str):
        self.type = shape_type
        self.rotation = 0
        self.x = GRID_WIDTH // 2 - 2
        self.y = 0
        self.locked = False
    
    def get_blocks(self) -> List[Tuple[int, int]]:
        shape = TETROMINO_SHAPES[self.type][self.rotation]
        return [(self.x + dx, self.y + dy) for dx, dy in shape]
    
    def get_ghost_blocks(self, grid: 'Grid') -> List[Tuple[int, int]]:
        ghost_y = self.y
        while not self._check_collision(self.x, ghost_y + 1, self.rotation, grid):
            ghost_y += 1
        shape = TETROMINO_SHAPES[self.type][self.rotation]
        return [(self.x + dx, ghost_y + dy) for dx, dy in shape]
    
    def _check_collision(self, x: int, y: int, rotation: int, grid: 'Grid') -> bool:
        shape = TETROMINO_SHAPES[self.type][rotation]
        for dx, dy in shape:
            bx, by = x + dx, y + dy
            if bx < 0 or bx >= GRID_WIDTH:
                return True
            if by >= GRID_HEIGHT:
                return True
            if by >= 0 and grid.cells[by][bx] is not None:
                return True
        return False
    
    def can_move_left(self, grid: 'Grid') -> bool:
        return not self._check_collision(self.x - 1, self.y, self.rotation, grid)
    
    def can_move_right(self, grid: 'Grid') -> bool:
        return not self._check_collision(self.x + 1, self.y, self.rotation, grid)
    
    def can_move_down(self, grid: 'Grid') -> bool:
        return not self._check_collision(self.x, self.y + 1, self.rotation, grid)
    
    def move_left(self, grid: 'Grid') -> bool:
        if self.can_move_left(grid):
            self.x -= 1
            return True
        return False
    
    def move_right(self, grid: 'Grid') -> bool:
        if self.can_move_right(grid):
            self.x += 1
            return True
        return False
    
    def move_down(self, grid: 'Grid') -> int:
        distance = 0
        while self.can_move_down(grid):
            self.y += 1
            distance += 1
        return distance
    
    def rotate(self, grid: 'Grid', clockwise: bool = True) -> Tuple[bool, int]:
        old_rotation = self.rotation
        new_rotation = (old_rotation + 1) % 4 if clockwise else (old_rotation - 1) % 4
        
        kick_table = WALL_KICKS['I'] if self.type == 'I' else WALL_KICKS['JLSTZ']
        kick_key = (old_rotation, new_rotation)
        
        if kick_key in kick_table:
            for i, (dx, dy) in enumerate(kick_table[kick_key]):
                if not self._check_collision(self.x + dx, self.y - dy, new_rotation, grid):
                    self.x += dx
                    self.y -= dy
                    self.rotation = new_rotation
                    return True, i
        
        return False, -1
    
    def hard_drop(self, grid: 'Grid') -> int:
        distance = 0
        while self.can_move_down(grid):
            self.y += 1
            distance += 1
        self.locked = True
        return distance

class RandomBag:
    def __init__(self):
        self.bag: List[str] = []
        self._refill()
    
    def _refill(self):
        pieces = ['I', 'O', 'T', 'S', 'Z', 'J', 'L']
        random.shuffle(pieces)
        self.bag = pieces + self.bag
    
    def next(self) -> str:
        if len(self.bag) <= 7:
            self._refill()
        return self.bag.pop()
    
    def peek(self, count: int = 5) -> List[str]:
        if len(self.bag) < count:
            self._refill()
        return self.bag[-count:]

class Grid:
    def __init__(self):
        self.width = GRID_WIDTH
        self.height = GRID_HEIGHT
        self.cells: List[List[Optional[str]]] = [[None for _ in range(self.width)] for _ in range(self.height)]
    
    def reset(self):
        self.cells = [[None for _ in range(self.width)] for _ in range(self.height)]
    
    def place_tetromino(self, tetromino: Tetromino) -> List[int]:
        for x, y in tetromino.get_blocks():
            if y >= 0:
                self.cells[y][x] = tetromino.type
        
        cleared_lines = []
        for y in range(self.height):
            if all(cell is not None for cell in self.cells[y]):
                cleared_lines.append(y)
        
        for line in sorted(cleared_lines, reverse=True):
            del self.cells[line]
            self.cells.insert(0, [None for _ in range(self.width)])
        
        return cleared_lines
    
    def add_garbage_lines(self, count: int, hole_count: int = 1):
        for _ in range(count):
            hole_positions = random.sample(range(self.width), min(hole_count, self.width))
            new_line = ['GARBAGE' if i not in hole_positions else None for i in range(self.width)]
            del self.cells[0]
            self.cells.append(new_line)
    
    def is_valid_position(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height
    
    def is_cell_empty(self, x: int, y: int) -> bool:
        if not self.is_valid_position(x, y):
            return False
        return self.cells[y][x] is None

class InputHandler:
    def __init__(self):
        self.key_config: Dict[str, int] = DEFAULT_KEYS.copy()
        self.key_states: Dict[str, bool] = {}
        self.key_just_pressed: Dict[str, bool] = {}
        self.delays: Dict[str, float] = {'left': 0.15, 'right': 0.15, 'soft_drop': 0.05}
        self.rates: Dict[str, float] = {'left': 0.03, 'right': 0.03, 'soft_drop': 0.02}
        self.timers: Dict[str, float] = {}
        self.repeat_active: Dict[str, bool] = {}
        
        for action in self.key_config:
            self.key_states[action] = False
            self.key_just_pressed[action] = False
            self.timers[action] = 0
            self.repeat_active[action] = False
    
    def update(self, dt: float, events: List[pygame.event.Event]):
        for action in self.key_just_pressed:
            self.key_just_pressed[action] = False
        
        for event in events:
            if event.type == pygame.KEYDOWN:
                for action, key in self.key_config.items():
                    if event.key == key and not self.key_states[action]:
                        self.key_states[action] = True
                        self.key_just_pressed[action] = True
                        self.timers[action] = 0
                        self.repeat_active[action] = False
            
            elif event.type == pygame.KEYUP:
                for action, key in self.key_config.items():
                    if event.key == key:
                        self.key_states[action] = False
                        self.timers[action] = 0
                        self.repeat_active[action] = False
        
        for action in self.delays:
            if self.key_states.get(action, False):
                self.timers[action] += dt
                if not self.repeat_active[action]:
                    if self.timers[action] >= self.delays[action]:
                        self.repeat_active[action] = True
                        self.timers[action] = 0
                else:
                    if self.timers[action] >= self.rates[action]:
                        self.key_just_pressed[action] = True
                        self.timers[action] = 0
    
    def is_pressed(self, action: str) -> bool:
        return self.key_states.get(action, False)
    
    def is_just_pressed(self, action: str) -> bool:
        return self.key_just_pressed.get(action, False)
    
    def remap_key(self, action: str, new_key: int):
        if action in self.key_config:
            self.key_config[action] = new_key
    
    def get_key_name(self, action: str) -> str:
        key = self.key_config.get(action)
        if key:
            return pygame.key.name(key)
        return 'Unknown'

class SoundManager:
    def __init__(self):
        self.enabled = True
        self.sounds: Dict[str, Optional[pygame.mixer.Sound]] = {}
        self._create_sounds()
    
    def _create_sounds(self):
        sample_rate = 44100
        duration = 0.1
        
        try:
            self.sounds['move'] = self._generate_beep(440, 0.05)
            self.sounds['rotate'] = self._generate_beep(660, 0.05)
            self.sounds['soft_drop'] = self._generate_beep(330, 0.05)
            self.sounds['hard_drop'] = self._generate_beep(220, 0.1)
            self.sounds['lock'] = self._generate_beep(550, 0.08)
            self.sounds['clear_single'] = self._generate_beep(880, 0.1)
            self.sounds['clear_double'] = self._generate_beep(990, 0.15)
            self.sounds['clear_triple'] = self._generate_beep(1100, 0.2)
            self.sounds['clear_tetris'] = self._generate_beep(1320, 0.3)
            self.sounds['t_spin'] = self._generate_beep(1760, 0.2)
            self.sounds['combo'] = self._generate_beep(1500, 0.1)
            self.sounds['level_up'] = self._generate_beep(2000, 0.4)
            self.sounds['game_over'] = self._generate_beep(150, 0.5)
            self.sounds['powerup'] = self._generate_beep(1200, 0.15)
        except:
            for key in self.sounds:
                self.sounds[key] = None
    
    def _generate_beep(self, frequency: float, duration: float) -> Optional[pygame.mixer.Sound]:
        try:
            sample_rate = 44100
            n_samples = int(round(duration * sample_rate))
            
            buf = bytearray()
            for i in range(n_samples):
                t = i / sample_rate
                val = int(128 + 127 * math.sin(2 * math.pi * frequency * t))
                buf.append(val)
                buf.append(val)
            
            sound = pygame.mixer.Sound(buffer=bytes(buf))
            sound.set_volume(0.3)
            return sound
        except:
            return None
    
    def play(self, sound_name: str):
        if not self.enabled:
            return
        sound = self.sounds.get(sound_name)
        if sound:
            try:
                sound.play()
            except:
                pass
    
    def toggle(self):
        self.enabled = not self.enabled

class ScoreManager:
    def __init__(self):
        self.score = 0
        self.lines_cleared = 0
        self.level = 1
        self.combo = 0
        self.high_score = 0
        self.b2b = False
        
        self.score_values = {
            'single': 100,
            'double': 300,
            'triple': 500,
            'tetris': 800,
            't_spin_single': 800,
            't_spin_double': 1200,
            't_spin_triple': 1600,
            'soft_drop': 1,
            'hard_drop': 2,
        }
    
    def reset(self):
        self.score = 0
        self.lines_cleared = 0
        self.level = 1
        self.combo = 0
        self.b2b = False
    
    def add_soft_drop(self, distance: int):
        self.score += distance * self.score_values['soft_drop']
    
    def add_hard_drop(self, distance: int):
        self.score += distance * self.score_values['hard_drop']
    
    def add_line_clear(self, lines: int, is_t_spin: bool = False, is_mini: bool = False) -> int:
        points = 0
        
        if is_t_spin:
            if lines == 1:
                points = self.score_values['t_spin_single']
            elif lines == 2:
                points = self.score_values['t_spin_double']
            elif lines == 3:
                points = self.score_values['t_spin_triple']
        else:
            if lines == 1:
                points = self.score_values['single']
            elif lines == 2:
                points = self.score_values['double']
            elif lines == 3:
                points = self.score_values['triple']
            elif lines == 4:
                points = self.score_values['tetris']
        
        if lines > 0:
            if self.b2b and (lines == 4 or is_t_spin):
                points = int(points * 1.5)
            
            if lines == 4 or is_t_spin:
                self.b2b = True
            else:
                self.b2b = False
            
            self.combo += 1
            combo_bonus = 50 * (self.combo - 1) * self.level
            points += combo_bonus
            
            points *= self.level
            
            self.score += points
            self.lines_cleared += lines
            
            old_level = self.level
            self.level = (self.lines_cleared // 10) + 1
            
            if self.level > old_level:
                return 1
        
        return 0
    
    def reset_combo(self):
        self.combo = 0
    
    def get_drop_speed(self) -> float:
        speeds = [
            1.0, 0.8, 0.6, 0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1,
            0.08, 0.06, 0.05, 0.04, 0.03, 0.025, 0.02, 0.015, 0.01, 0.008
        ]
        index = min(self.level - 1, len(speeds) - 1)
        return speeds[index]
    
    def update_high_score(self):
        if self.score > self.high_score:
            self.high_score = self.score
            return True
        return False

class ParticleSystem:
    def __init__(self):
        self.particles: List[Particle] = []
    
    def emit(self, x: float, y: float, color: Tuple[int, int, int], count: int = 10):
        for _ in range(count):
            angle = random.uniform(0, math.pi * 2)
            speed = random.uniform(50, 200)
            life = random.uniform(0.3, 0.8)
            size = random.uniform(2, 6)
            
            particle = Particle(
                x=x,
                y=y,
                vx=math.cos(angle) * speed,
                vy=math.sin(angle) * speed - 50,
                color=color,
                life=life,
                max_life=life,
                size=size
            )
            self.particles.append(particle)
    
    def emit_line_clear(self, line_index: int, colors: List[Tuple[int, int, int]]):
        y = GRID_OFFSET_Y + line_index * BLOCK_SIZE + BLOCK_SIZE / 2
        for x in range(GRID_WIDTH):
            px = GRID_OFFSET_X + x * BLOCK_SIZE + BLOCK_SIZE / 2
            color = colors[x] if x < len(colors) else (255, 255, 255)
            self.emit(px, y, color, count=3)
    
    def update(self, dt: float):
        gravity = 300
        for i in range(len(self.particles) - 1, -1, -1):
            p = self.particles[i]
            p.vy += gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.life -= dt
            
            if p.life <= 0:
                self.particles.pop(i)
    
    def draw(self, surface: pygame.Surface):
        for p in self.particles:
            alpha = int(255 * (p.life / p.max_life))
            size = int(p.size * (p.life / p.max_life))
            
            temp_surface = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
            pygame.draw.circle(temp_surface, (*p.color, alpha), (size, size), size)
            surface.blit(temp_surface, (int(p.x - size), int(p.y - size)))

class ScreenShake:
    def __init__(self):
        self.intensity = 0
        self.duration = 0
        self.time = 0
        self.offset_x = 0
        self.offset_y = 0
    
    def trigger(self, intensity: float = 5, duration: float = 0.2):
        self.intensity = max(self.intensity, intensity)
        self.duration = max(self.duration, duration)
        self.time = 0
    
    def update(self, dt: float):
        if self.time < self.duration:
            self.time += dt
            progress = 1 - (self.time / self.duration)
            current_intensity = self.intensity * progress
            
            self.offset_x = random.uniform(-current_intensity, current_intensity)
            self.offset_y = random.uniform(-current_intensity, current_intensity)
        else:
            self.offset_x = 0
            self.offset_y = 0
    
    def get_offset(self) -> Tuple[int, int]:
        return (int(self.offset_x), int(self.offset_y))

class PowerUp:
    def __init__(self, powerup_type: PowerUpType, x: int, y: int):
        self.type = powerup_type
        self.x = x
        self.y = y
        self.active = True
        self.animation_time = 0
    
    def update(self, dt: float):
        self.animation_time += dt
    
    def get_color(self) -> Tuple[int, int, int]:
        colors = {
            PowerUpType.CLEAR_LINE: (0, 255, 255),
            PowerUpType.SLOW_DOWN: (0, 255, 0),
            PowerUpType.BOMB: (255, 100, 0),
            PowerUpType.SHIELD: (255, 255, 0),
        }
        return colors.get(self.type, (255, 255, 255))
    
    def get_symbol(self) -> str:
        symbols = {
            PowerUpType.CLEAR_LINE: 'L',
            PowerUpType.SLOW_DOWN: 'S',
            PowerUpType.BOMB: 'B',
            PowerUpType.SHIELD: 'H',
        }
        return symbols.get(self.type, '?')

class Renderer:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.font_large = pygame.font.Font(None, 48)
        self.font_medium = pygame.font.Font(None, 36)
        self.font_small = pygame.font.Font(None, 24)
        self.particle_system = ParticleSystem()
        self.screen_shake = ScreenShake()
        self.clear_animation: Optional[ClearAnimation] = None
    
    def draw_grid(self, grid: Grid, offset: Tuple[int, int] = (0, 0)):
        ox, oy = offset
        
        for y in range(GRID_VISIBLE_HEIGHT):
            for x in range(GRID_WIDTH):
                rect = pygame.Rect(
                    GRID_OFFSET_X + x * BLOCK_SIZE + ox,
                    GRID_OFFSET_Y + y * BLOCK_SIZE + oy,
                    BLOCK_SIZE - 1,
                    BLOCK_SIZE - 1
                )
                
                cell_value = grid.cells[y][x]
                if cell_value is not None:
                    if cell_value == 'GARBAGE':
                        color = (100, 100, 100)
                    else:
                        color = COLORS.get(cell_value, COLORS['EMPTY'])
                    pygame.draw.rect(self.screen, color, rect)
                    pygame.draw.rect(self.screen, (255, 255, 255), rect, 1)
                else:
                    pygame.draw.rect(self.screen, COLORS['GRID_LINE'], rect, 1)
    
    def draw_tetromino(self, tetromino: Tetromino, offset: Tuple[int, int] = (0, 0), ghost: bool = False):
        ox, oy = offset
        color = COLORS.get(tetromino.type, (255, 255, 255))
        
        if ghost:
            color = COLORS['GHOST']
            blocks = tetromino.get_ghost_blocks(Grid())
        else:
            blocks = tetromino.get_blocks()
        
        for x, y in blocks:
            if y >= 0 and y < GRID_VISIBLE_HEIGHT:
                rect = pygame.Rect(
                    GRID_OFFSET_X + x * BLOCK_SIZE + ox,
                    GRID_OFFSET_Y + y * BLOCK_SIZE + oy,
                    BLOCK_SIZE - 1,
                    BLOCK_SIZE - 1
                )
                pygame.draw.rect(self.screen, color, rect)
                if not ghost:
                    pygame.draw.rect(self.screen, (255, 255, 255), rect, 1)
    
    def draw_ghost(self, tetromino: Tetromino, grid: Grid, offset: Tuple[int, int] = (0, 0)):
        ox, oy = offset
        blocks = tetromino.get_ghost_blocks(grid)
        
        for x, y in blocks:
            if y >= 0 and y < GRID_VISIBLE_HEIGHT:
                rect = pygame.Rect(
                    GRID_OFFSET_X + x * BLOCK_SIZE + ox,
                    GRID_OFFSET_Y + y * BLOCK_SIZE + oy,
                    BLOCK_SIZE - 1,
                    BLOCK_SIZE - 1
                )
                pygame.draw.rect(self.screen, COLORS['GHOST'], rect, 2)
    
    def draw_next_pieces(self, bag: RandomBag, offset: Tuple[int, int] = (0, 0)):
        ox, oy = offset
        preview = bag.peek(5)
        
        title = self.font_medium.render("Next", True, COLORS['TEXT'])
        self.screen.blit(title, (ox, oy))
        
        for i, piece_type in enumerate(preview):
            shape = TETROMINO_SHAPES[piece_type][0]
            color = COLORS.get(piece_type, (255, 255, 255))
            
            min_x = min(dx for dx, dy in shape)
            max_x = max(dx for dx, dy in shape)
            min_y = min(dy for dx, dy in shape)
            max_y = max(dy for dx, dy in shape)
            
            center_x = ox + 60
            center_y = oy + 60 + i * 80
            
            for dx, dy in shape:
                rect = pygame.Rect(
                    center_x + (dx - 1.5) * 15,
                    center_y + (dy - 0.5) * 15,
                    14,
                    14
                )
                pygame.draw.rect(self.screen, color, rect)
                pygame.draw.rect(self.screen, (255, 255, 255), rect, 1)
    
    def draw_hold_piece(self, hold_piece: Optional[str], can_hold: bool, offset: Tuple[int, int] = (0, 0)):
        ox, oy = offset
        
        title = self.font_medium.render("Hold", True, COLORS['TEXT'])
        self.screen.blit(title, (ox, oy))
        
        if hold_piece:
            shape = TETROMINO_SHAPES[hold_piece][0]
            color = COLORS.get(hold_piece, (255, 255, 255))
            
            if not can_hold:
                color = tuple(c // 2 for c in color)
            
            center_x = ox + 60
            center_y = oy + 60
            
            for dx, dy in shape:
                rect = pygame.Rect(
                    center_x + (dx - 1.5) * 15,
                    center_y + (dy - 0.5) * 15,
                    14,
                    14
                )
                pygame.draw.rect(self.screen, color, rect)
                pygame.draw.rect(self.screen, (255, 255, 255), rect, 1)
    
    def draw_score(self, score_manager: ScoreManager, offset: Tuple[int, int] = (0, 0)):
        ox, oy = offset
        
        score_text = self.font_medium.render(f"Score: {score_manager.score}", True, COLORS['TEXT'])
        level_text = self.font_medium.render(f"Level: {score_manager.level}", True, COLORS['TEXT'])
        lines_text = self.font_small.render(f"Lines: {score_manager.lines_cleared}", True, COLORS['TEXT'])
        high_score_text = self.font_small.render(f"High Score: {score_manager.high_score}", True, COLORS['TEXT'])
        
        if score_manager.combo > 1:
            combo_text = self.font_medium.render(f"Combo x{score_manager.combo}", True, (255, 255, 0))
            self.screen.blit(combo_text, (ox, oy + 120))
        
        self.screen.blit(score_text, (ox, oy))
        self.screen.blit(level_text, (ox, oy + 30))
        self.screen.blit(lines_text, (ox, oy + 60))
        self.screen.blit(high_score_text, (ox, oy + 85))
    
    def draw_powerups(self, powerups: List[PowerUp], offset: Tuple[int, int] = (0, 0)):
        ox, oy = offset
        
        for powerup in powerups:
            if not powerup.active:
                continue
            
            x = GRID_OFFSET_X + powerup.x * BLOCK_SIZE + ox
            y = GRID_OFFSET_Y + powerup.y * BLOCK_SIZE + oy
            
            pulse = math.sin(powerup.animation_time * 5) * 0.2 + 0.8
            color = tuple(int(c * pulse) for c in powerup.get_color())
            
            rect = pygame.Rect(x + 2, y + 2, BLOCK_SIZE - 4, BLOCK_SIZE - 4)
            pygame.draw.rect(self.screen, color, rect, border_radius=5)
            
            symbol = self.font_medium.render(powerup.get_symbol(), True, (0, 0, 0))
            symbol_rect = symbol.get_rect(center=(x + BLOCK_SIZE // 2, y + BLOCK_SIZE // 2))
            self.screen.blit(symbol, symbol_rect)
    
    def draw_clear_animation(self, offset: Tuple[int, int] = (0, 0)):
        if not self.clear_animation:
            return
        
        ox, oy = offset
        progress = self.clear_animation.progress / self.clear_animation.duration
        
        for line in self.clear_animation.lines:
            y = GRID_OFFSET_Y + line * BLOCK_SIZE + oy
            alpha = int(255 * (1 - progress))
            width = int(GRID_WIDTH * BLOCK_SIZE * (1 - progress * 0.5))
            
            flash_surface = pygame.Surface((width, BLOCK_SIZE), pygame.SRCALPHA)
            flash_surface.fill((255, 255, 255, alpha))
            self.screen.blit(flash_surface, (GRID_OFFSET_X + ox + (GRID_WIDTH * BLOCK_SIZE - width) // 2, y))
    
    def draw_menu(self, selected_index: int = 0):
        self.screen.fill((20, 20, 40))
        
        title = self.font_large.render("TETRIS", True, (0, 255, 255))
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 100))
        self.screen.blit(title, title_rect)
        
        menu_items = ["Start Game", "Settings", "Quit"]
        for i, item in enumerate(menu_items):
            color = (255, 255, 0) if i == selected_index else COLORS['TEXT']
            text = self.font_medium.render(item, True, color)
            text_rect = text.get_rect(center=(SCREEN_WIDTH // 2, 250 + i * 60))
            self.screen.blit(text, text_rect)
        
        instructions = self.font_small.render("Use Arrow Keys to select, Enter to confirm", True, COLORS['TEXT'])
        instructions_rect = instructions.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 50))
        self.screen.blit(instructions, instructions_rect)
    
    def draw_pause_menu(self, selected_index: int = 0):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 128))
        self.screen.blit(overlay, (0, 0))
        
        title = self.font_large.render("PAUSED", True, COLORS['TEXT'])
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 150))
        self.screen.blit(title, title_rect)
        
        menu_items = ["Resume", "Restart", "Main Menu"]
        for i, item in enumerate(menu_items):
            color = (255, 255, 0) if i == selected_index else COLORS['TEXT']
            text = self.font_medium.render(item, True, color)
            text_rect = text.get_rect(center=(SCREEN_WIDTH // 2, 250 + i * 60))
            self.screen.blit(text, text_rect)
    
    def draw_game_over(self, score: int, high_score: int, is_new_high_score: bool):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))
        
        title = self.font_large.render("GAME OVER", True, (255, 0, 0))
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 150))
        self.screen.blit(title, title_rect)
        
        if is_new_high_score:
            new_high = self.font_medium.render("NEW HIGH SCORE!", True, (255, 255, 0))
            new_high_rect = new_high.get_rect(center=(SCREEN_WIDTH // 2, 220))
            self.screen.blit(new_high, new_high_rect)
        
        score_text = self.font_medium.render(f"Score: {score}", True, COLORS['TEXT'])
        high_score_text = self.font_medium.render(f"High Score: {high_score}", True, COLORS['TEXT'])
        
        score_rect = score_text.get_rect(center=(SCREEN_WIDTH // 2, 300))
        high_score_rect = high_score_text.get_rect(center=(SCREEN_WIDTH // 2, 350))
        
        self.screen.blit(score_text, score_rect)
        self.screen.blit(high_score_text, high_score_rect)
        
        restart = self.font_small.render("Press Enter to restart or Escape for menu", True, COLORS['TEXT'])
        restart_rect = restart.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 80))
        self.screen.blit(restart, restart_rect)
    
    def draw_settings(self, selected_index: int = 0, sound_enabled: bool = True):
        self.screen.fill((20, 20, 40))
        
        title = self.font_large.render("SETTINGS", True, COLORS['TEXT'])
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 80))
        self.screen.blit(title, title_rect)
        
        menu_items = ["Configure Keys", f"Sound: {'On' if sound_enabled else 'Off'}", "Back"]
        for i, item in enumerate(menu_items):
            color = (255, 255, 0) if i == selected_index else COLORS['TEXT']
            text = self.font_medium.render(item, True, color)
            text_rect = text.get_rect(center=(SCREEN_WIDTH // 2, 180 + i * 60))
            self.screen.blit(text, text_rect)
    
    def draw_key_config(self, input_handler: InputHandler, selected_index: int = 0, waiting_for_key: bool = False):
        self.screen.fill((20, 20, 40))
        
        title = self.font_large.render("KEY CONFIGURATION", True, COLORS['TEXT'])
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 60))
        self.screen.blit(title, title_rect)
        
        if waiting_for_key:
            prompt = self.font_medium.render("Press a key...", True, (255, 255, 0))
            prompt_rect = prompt.get_rect(center=(SCREEN_WIDTH // 2, 120))
            self.screen.blit(prompt, prompt_rect)
        
        key_actions = list(input_handler.key_config.keys())
        action_names = {
            'left': 'Move Left',
            'right': 'Move Right',
            'soft_drop': 'Soft Drop',
            'hard_drop': 'Hard Drop',
            'rotate_cw': 'Rotate CW',
            'rotate_ccw': 'Rotate CCW',
            'hold': 'Hold',
            'pause': 'Pause',
        }
        
        for i, action in enumerate(key_actions):
            color = (255, 255, 0) if i == selected_index else COLORS['TEXT']
            name = action_names.get(action, action)
            key_name = input_handler.get_key_name(action)
            
            text = self.font_small.render(f"{name}:", True, color)
            key_text = self.font_small.render(key_name.upper(), True, (255, 255, 255) if i == selected_index else color)
            
            self.screen.blit(text, (150, 150 + i * 40))
            self.screen.blit(key_text, (400, 150 + i * 40))
        
        back = self.font_small.render("Press Escape to go back", True, COLORS['TEXT'])
        back_rect = back.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 50))
        self.screen.blit(back, back_rect)
    
    def update(self, dt: float):
        self.particle_system.update(dt)
        self.screen_shake.update(dt)
        
        if self.clear_animation:
            self.clear_animation.progress += dt
            if self.clear_animation.progress >= self.clear_animation.duration:
                self.clear_animation = None
    
    def start_clear_animation(self, lines: List[int], grid: Grid):
        self.clear_animation = ClearAnimation(lines=lines, progress=0)
        
        for line in lines:
            colors = []
            for x in range(GRID_WIDTH):
                cell = grid.cells[line][x]
                if cell and cell != 'GARBAGE':
                    colors.append(COLORS.get(cell, (255, 255, 255)))
                else:
                    colors.append((100, 100, 100))
            self.particle_system.emit_line_clear(line, colors)
        
        self.screen_shake.trigger(intensity=10, duration=0.3)

class SaveManager:
    def __init__(self, filename: str = SAVE_FILE):
        self.filename = filename
    
    def save(self, data: Dict[str, Any]):
        try:
            with open(self.filename, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving: {e}")
    
    def load(self) -> Dict[str, Any]:
        if not os.path.exists(self.filename):
            return {}
        
        try:
            with open(self.filename, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading: {e}")
            return {}
    
    def save_high_score(self, high_score: int):
        data = self.load()
        data['high_score'] = high_score
        self.save(data)
    
    def load_high_score(self) -> int:
        data = self.load()
        return data.get('high_score', 0)
    
    def save_key_config(self, key_config: Dict[str, int]):
        data = self.load()
        data['key_config'] = key_config
        self.save(data)
    
    def load_key_config(self) -> Optional[Dict[str, int]]:
        data = self.load()
        return data.get('key_config')

class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Advanced Tetris")
        self.clock = pygame.time.Clock()
        
        self.grid = Grid()
        self.bag = RandomBag()
        self.current_piece: Optional[Tetromino] = None
        self.hold_piece: Optional[str] = None
        self.can_hold = True
        
        self.input_handler = InputHandler()
        self.sound_manager = SoundManager()
        self.score_manager = ScoreManager()
        self.renderer = Renderer(self.screen)
        self.save_manager = SaveManager()
        
        self.state = GameState.MENU
        self.menu_selected = 0
        self.settings_selected = 0
        self.key_config_selected = 0
        self.waiting_for_key = False
        self.pause_selected = 0
        
        self.drop_timer = 0
        self.lock_timer = 0
        self.lock_delay = 0.5
        self.lock_reset_count = 0
        self.max_lock_resets = 15
        
        self.last_move_was_rotation = False
        self.last_move_kick_index = -1
        
        self.powerups: List[PowerUp] = []
        self.shield_active = False
        self.slow_down_active = False
        self.slow_down_timer = 0
        
        self.is_new_high_score = False
        
        self._load_saved_data()
        self._spawn_new_piece()
    
    def _load_saved_data(self):
        high_score = self.save_manager.load_high_score()
        self.score_manager.high_score = high_score
        
        key_config = self.save_manager.load_key_config()
        if key_config:
            for action, key in key_config.items():
                if action in self.input_handler.key_config:
                    self.input_handler.key_config[action] = key
    
    def _spawn_new_piece(self):
        piece_type = self.bag.next()
        self.current_piece = Tetromino(piece_type)
        self.can_hold = True
        self.lock_timer = 0
        self.lock_reset_count = 0
        
        if not self.current_piece.can_move_down(self.grid):
            self._game_over()
    
    def _hold_current_piece(self):
        if not self.can_hold or not self.current_piece:
            return
        
        current_type = self.current_piece.type
        
        if self.hold_piece:
            self.current_piece = Tetromino(self.hold_piece)
        else:
            self._spawn_new_piece()
        
        self.hold_piece = current_type
        self.can_hold = False
        self.lock_timer = 0
        self.lock_reset_count = 0
        
        self.sound_manager.play('rotate')
    
    def _handle_soft_drop(self):
        if not self.current_piece:
            return
        
        if self.current_piece.move_down(self.grid) > 0:
            self.score_manager.add_soft_drop(1)
            self.lock_timer = 0
            self.lock_reset_count = 0
            self.sound_manager.play('soft_drop')
    
    def _handle_hard_drop(self):
        if not self.current_piece:
            return
        
        distance = self.current_piece.hard_drop(self.grid)
        self.score_manager.add_hard_drop(distance)
        self.sound_manager.play('hard_drop')
        self._lock_piece()
    
    def _handle_move(self, direction: str):
        if not self.current_piece:
            return
        
        moved = False
        if direction == 'left':
            moved = self.current_piece.move_left(self.grid)
        elif direction == 'right':
            moved = self.current_piece.move_right(self.grid)
        
        if moved:
            self.lock_timer = 0
            if self.lock_reset_count < self.max_lock_resets:
                self.lock_reset_count += 1
            self.sound_manager.play('move')
            self.last_move_was_rotation = False
    
    def _handle_rotate(self, clockwise: bool = True):
        if not self.current_piece:
            return
        
        rotated, kick_index = self.current_piece.rotate(self.grid, clockwise)
        
        if rotated:
            self.lock_timer = 0
            if self.lock_reset_count < self.max_lock_resets:
                self.lock_reset_count += 1
            self.sound_manager.play('rotate')
            self.last_move_was_rotation = True
            self.last_move_kick_index = kick_index
    
    def _check_t_spin(self) -> bool:
        if not self.current_piece or self.current_piece.type != 'T':
            return False
        
        if not self.last_move_was_rotation:
            return False
        
        x, y = self.current_piece.x, self.current_piece.y
        
        corners = [
            (x, y),
            (x + 2, y),
            (x, y + 2),
            (x + 2, y + 2),
        ]
        
        filled_corners = 0
        for cx, cy in corners:
            if not self.grid.is_cell_empty(cx, cy):
                filled_corners += 1
        
        return filled_corners >= 3
    
    def _lock_piece(self):
        if not self.current_piece:
            return
        
        is_t_spin = self._check_t_spin()
        
        cleared_lines = self.grid.place_tetromino(self.current_piece)
        
        if cleared_lines:
            leveled_up = self.score_manager.add_line_clear(len(cleared_lines), is_t_spin)
            
            if is_t_spin:
                self.sound_manager.play('t_spin')
                self.renderer.screen_shake.trigger(15, 0.4)
            
            if len(cleared_lines) == 1:
                self.sound_manager.play('clear_single')
            elif len(cleared_lines) == 2:
                self.sound_manager.play('clear_double')
            elif len(cleared_lines) == 3:
                self.sound_manager.play('clear_triple')
            elif len(cleared_lines) == 4:
                self.sound_manager.play('clear_tetris')
            
            if self.score_manager.combo > 1:
                self.sound_manager.play('combo')
            
            if leveled_up:
                self.sound_manager.play('level_up')
                self.renderer.screen_shake.trigger(8, 0.3)
            
            self.renderer.start_clear_animation(cleared_lines, self.grid)
        else:
            self.score_manager.reset_combo()
            self.sound_manager.play('lock')
        
        self._check_powerup_collision()
        
        if random.random() < 0.05 and len(self.powerups) < 3:
            self._spawn_powerup()
        
        if random.random() < 0.02 * self.score_manager.level and not self.shield_active:
            self.grid.add_garbage_lines(1)
        
        self._spawn_new_piece()
    
    def _spawn_powerup(self):
        types = list(PowerUpType)
        powerup_type = random.choice(types)
        x = random.randint(0, GRID_WIDTH - 1)
        y = random.randint(GRID_HEIGHT // 2, GRID_HEIGHT - 3)
        
        powerup = PowerUp(powerup_type, x, y)
        self.powerups.append(powerup)
    
    def _check_powerup_collision(self):
        if not self.current_piece:
            return
        
        blocks = self.current_piece.get_blocks()
        
        for powerup in self.powerups:
            if not powerup.active:
                continue
            
            for bx, by in blocks:
                if bx == powerup.x and by == powerup.y:
                    self._activate_powerup(powerup)
                    powerup.active = False
                    break
        
        self.powerups = [p for p in self.powerups if p.active]
    
    def _activate_powerup(self, powerup: PowerUp):
        self.sound_manager.play('powerup')
        self.renderer.screen_shake.trigger(5, 0.2)
        
        if powerup.type == PowerUpType.CLEAR_LINE:
            for y in range(GRID_HEIGHT - 1, -1, -1):
                if any(cell is not None for cell in self.grid.cells[y]):
                    self.grid.cells[y] = [None] * GRID_WIDTH
                    self.score_manager.lines_cleared += 1
                    break
        
        elif powerup.type == PowerUpType.SLOW_DOWN:
            self.slow_down_active = True
            self.slow_down_timer = 10
        
        elif powerup.type == PowerUpType.BOMB:
            for _ in range(3):
                for y in range(GRID_HEIGHT - 1, -1, -1):
                    if any(cell is not None for cell in self.grid.cells[y]):
                        self.grid.cells[y] = [None] * GRID_WIDTH
                        self.score_manager.lines_cleared += 1
                        break
        
        elif powerup.type == PowerUpType.SHIELD:
            self.shield_active = True
    
    def _game_over(self):
        self.state = GameState.GAME_OVER
        self.is_new_high_score = self.score_manager.update_high_score()
        
        if self.is_new_high_score:
            self.save_manager.save_high_score(self.score_manager.high_score)
        
        self.sound_manager.play('game_over')
    
    def _reset_game(self):
        self.grid.reset()
        self.bag = RandomBag()
        self.hold_piece = None
        self.can_hold = True
        self.powerups = []
        self.shield_active = False
        self.slow_down_active = False
        self.slow_down_timer = 0
        self.is_new_high_score = False
        
        self.score_manager.reset()
        self.score_manager.high_score = self.save_manager.load_high_score()
        
        self._spawn_new_piece()
        self.state = GameState.PLAYING
    
    def _update_game(self, dt: float, events: List[pygame.event.Event]):
        self.input_handler.update(dt, events)
        
        if self.slow_down_active:
            self.slow_down_timer -= dt
            if self.slow_down_timer <= 0:
                self.slow_down_active = False
        
        drop_speed = self.score_manager.get_drop_speed()
        if self.slow_down_active:
            drop_speed *= 2
        
        self.drop_timer += dt
        if self.drop_timer >= drop_speed:
            self.drop_timer = 0
            if self.current_piece and self.current_piece.can_move_down(self.grid):
                self.current_piece.move_down(self.grid)
                self.lock_timer = 0
            else:
                self.lock_timer += drop_speed
        
        if self.current_piece and not self.current_piece.can_move_down(self.grid):
            self.lock_timer += dt
            if self.lock_timer >= self.lock_delay:
                self._lock_piece()
        
        if self.input_handler.is_just_pressed('left'):
            self._handle_move('left')
        if self.input_handler.is_just_pressed('right'):
            self._handle_move('right')
        if self.input_handler.is_just_pressed('soft_drop'):
            self._handle_soft_drop()
        if self.input_handler.is_just_pressed('hard_drop'):
            self._handle_hard_drop()
        if self.input_handler.is_just_pressed('rotate_cw'):
            self._handle_rotate(True)
        if self.input_handler.is_just_pressed('rotate_ccw'):
            self._handle_rotate(False)
        if self.input_handler.is_just_pressed('hold'):
            self._hold_current_piece()
        if self.input_handler.is_just_pressed('pause'):
            self.state = GameState.PAUSED
            self.pause_selected = 0
        
        for powerup in self.powerups:
            powerup.update(dt)
        
        self.renderer.update(dt)
    
    def _update_menu(self, dt: float, events: List[pygame.event.Event]):
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    self.menu_selected = (self.menu_selected - 1) % 3
                elif event.key == pygame.K_DOWN:
                    self.menu_selected = (self.menu_selected + 1) % 3
                elif event.key == pygame.K_RETURN:
                    if self.menu_selected == 0:
                        self._reset_game()
                    elif self.menu_selected == 1:
                        self.state = GameState.SETTINGS
                        self.settings_selected = 0
                    elif self.menu_selected == 2:
                        pygame.quit()
                        exit()
    
    def _update_paused(self, dt: float, events: List[pygame.event.Event]):
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    self.pause_selected = (self.pause_selected - 1) % 3
                elif event.key == pygame.K_DOWN:
                    self.pause_selected = (self.pause_selected + 1) % 3
                elif event.key == pygame.K_RETURN:
                    if self.pause_selected == 0:
                        self.state = GameState.PLAYING
                    elif self.pause_selected == 1:
                        self._reset_game()
                    elif self.pause_selected == 2:
                        self.state = GameState.MENU
                        self.menu_selected = 0
                elif event.key == pygame.K_ESCAPE:
                    self.state = GameState.PLAYING
    
    def _update_settings(self, dt: float, events: List[pygame.event.Event]):
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    self.settings_selected = (self.settings_selected - 1) % 3
                elif event.key == pygame.K_DOWN:
                    self.settings_selected = (self.settings_selected + 1) % 3
                elif event.key == pygame.K_RETURN:
                    if self.settings_selected == 0:
                        self.state = GameState.KEY_CONFIG
                        self.key_config_selected = 0
                    elif self.settings_selected == 1:
                        self.sound_manager.toggle()
                    elif self.settings_selected == 2:
                        self.state = GameState.MENU
                        self.menu_selected = 0
                elif event.key == pygame.K_ESCAPE:
                    self.state = GameState.MENU
                    self.menu_selected = 0
    
    def _update_key_config(self, dt: float, events: List[pygame.event.Event]):
        if self.waiting_for_key:
            for event in events:
                if event.type == pygame.KEYDOWN:
                    if event.key != pygame.K_ESCAPE:
                        actions = list(self.input_handler.key_config.keys())
                        action = actions[self.key_config_selected]
                        self.input_handler.remap_key(action, event.key)
                        self.save_manager.save_key_config(self.input_handler.key_config)
                    self.waiting_for_key = False
        else:
            for event in events:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_UP:
                        self.key_config_selected = (self.key_config_selected - 1) % len(self.input_handler.key_config)
                    elif event.key == pygame.K_DOWN:
                        self.key_config_selected = (self.key_config_selected + 1) % len(self.input_handler.key_config)
                    elif event.key == pygame.K_RETURN:
                        self.waiting_for_key = True
                    elif event.key == pygame.K_ESCAPE:
                        self.state = GameState.SETTINGS
                        self.settings_selected = 0
    
    def _update_game_over(self, dt: float, events: List[pygame.event.Event]):
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    self._reset_game()
                elif event.key == pygame.K_ESCAPE:
                    self.state = GameState.MENU
                    self.menu_selected = 0
    
    def _render_game(self):
        self.screen.fill((20, 20, 40))
        
        offset = self.renderer.screen_shake.get_offset()
        
        self.renderer.draw_grid(self.grid, offset)
        
        if self.current_piece:
            self.renderer.draw_ghost(self.current_piece, self.grid, offset)
            self.renderer.draw_tetromino(self.current_piece, offset)
        
        self.renderer.draw_powerups(self.powerups, offset)
        self.renderer.draw_clear_animation(offset)
        self.renderer.particle_system.draw(self.screen)
        
        self.renderer.draw_next_pieces(self.bag, (SCREEN_WIDTH - 150, 50))
        self.renderer.draw_hold_piece(self.hold_piece, self.can_hold, (50, 50))
        self.renderer.draw_score(self.score_manager, (50, 200))
        
        if self.slow_down_active:
            slow_text = self.font_small.render(f"Slow Down: {int(self.slow_down_timer)}s", True, (0, 255, 0))
            self.screen.blit(slow_text, (50, 350))
        
        if self.shield_active:
            shield_text = self.font_small.render("Shield Active", True, (255, 255, 0))
            self.screen.blit(shield_text, (50, 380))
    
    def run(self):
        running = True
        
        while running:
            dt = self.clock.tick(60) / 1000.0
            
            events = pygame.event.get()
            for event in events:
                if event.type == pygame.QUIT:
                    running = False
            
            if self.state == GameState.MENU:
                self._update_menu(dt, events)
                self.renderer.draw_menu(self.menu_selected)
            elif self.state == GameState.PLAYING:
                self._update_game(dt, events)
                self._render_game()
            elif self.state == GameState.PAUSED:
                self._update_paused(dt, events)
                self._render_game()
                self.renderer.draw_pause_menu(self.pause_selected)
            elif self.state == GameState.SETTINGS:
                self._update_settings(dt, events)
                self.renderer.draw_settings(self.settings_selected, self.sound_manager.enabled)
            elif self.state == GameState.KEY_CONFIG:
                self._update_key_config(dt, events)
                self.renderer.draw_key_config(self.input_handler, self.key_config_selected, self.waiting_for_key)
            elif self.state == GameState.GAME_OVER:
                self._update_game_over(dt, events)
                self._render_game()
                self.renderer.draw_game_over(
                    self.score_manager.score,
                    self.score_manager.high_score,
                    self.is_new_high_score
                )
            
            pygame.display.flip()
        
        pygame.quit()

if __name__ == '__main__':
    game = Game()
    game.run()
