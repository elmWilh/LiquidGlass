import pygame
from glass_engine import GlassRenderer, GlassPanel

# Установи разрешение побольше для четкости
WIDTH, HEIGHT = 1280, 720

def main():
    pygame.init()
    pygame.display.set_mode((WIDTH, HEIGHT), pygame.DOUBLEBUF | pygame.OPENGL)
    pygame.display.set_caption("Apple-Style Frosted Glass UI")
    
    # Инициализация рендерера
    renderer = GlassRenderer(WIDTH, HEIGHT, "background.jpg")
    
    # Создаем пресеты панелей
    panels = [
        # Большое центральное "стекло"
        GlassPanel(0.5, 0.5, 0.6, 0.7, radius=0.12),
        # Маленькое акцентное окно
        GlassPanel(0.8, 0.2, 0.25, 0.3, radius=0.05)
    ]
    
    # Тонкая настройка эффекта Apple
    panels[0].magnification = 1.3  # Легкий зум
    panels[0].blur_mix = 0.85     # Глубокое размытие
    
    active_panel = None
    offset = [0, 0]
    
    clock = pygame.time.Clock()
    running = True
    
    while running:
        mx, my = pygame.mouse.get_pos()
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.MOUSEBUTTONDOWN:
                # Берем панель, которая "выше" всех (с конца списка)
                for p in reversed(panels):
                    if p.is_inside(mx, my, WIDTH, HEIGHT):
                        active_panel = p
                        offset = [p.x - mx / WIDTH, p.y - my / HEIGHT]
                        break
            
            elif event.type == pygame.MOUSEBUTTONUP:
                active_panel = None

        if active_panel:
            active_panel.x = (mx / WIDTH) + offset[0]
            active_panel.y = (my / HEIGHT) + offset[1]

        # Отрисовка
        renderer.render(panels)
        pygame.display.flip()
        clock.tick(60)

    pygame.quit()

if __name__ == "__main__":
    main()