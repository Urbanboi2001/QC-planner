import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

prs = Presentation()
prs.slide_width = Inches(13.33)
prs.slide_height = Inches(7.5)

# SLIDE 1: Title Slide
blank_slide_layout = prs.slide_layouts[6]
slide1 = prs.slides.add_slide(blank_slide_layout)

txBox1 = slide1.shapes.add_textbox(Inches(1), Inches(2.5), Inches(11.33), Inches(1))
title_p = txBox1.text_frame.paragraphs[0]
title_p.text = "QC Planner: Next-Generation Sample Analysis Workflow"
title_p.font.bold = True
title_p.font.size = Pt(44)
title_p.font.color.rgb = RGBColor(0, 51, 102)
title_p.alignment = PP_ALIGN.CENTER

txBox2 = slide1.shapes.add_textbox(Inches(1), Inches(3.5), Inches(11.33), Inches(0.5))
p2 = txBox2.text_frame.paragraphs[0]
p2.text = "A feature-rich, interactive digital workspace for modern labs."
p2.font.size = Pt(24)
p2.font.color.rgb = RGBColor(100, 100, 100)
p2.alignment = PP_ALIGN.CENTER


def add_feature_slide(title, screenshot_path, bullet_points):
    slide = prs.slides.add_slide(blank_slide_layout)
    
    # Title
    txBox = slide.shapes.add_textbox(Inches(0.5), Inches(0.4), Inches(12), Inches(1))
    p = txBox.text_frame.paragraphs[0]
    p.text = title
    p.font.bold = True
    p.font.size = Pt(36)
    p.font.color.rgb = RGBColor(0, 51, 102)
    
    # Image
    if os.path.exists(screenshot_path):
        try:
            slide.shapes.add_picture(screenshot_path, Inches(5.5), Inches(1.5), width=Inches(7.33))
        except Exception as e:
            print(f"Could not load {screenshot_path}: {e}")
    else:
        print(f"File not found: {screenshot_path}")

    # Text bullets
    txFeature = slide.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(4.8), Inches(5))
    tf = txFeature.text_frame
    tf.word_wrap = True
    
    for title_txt, desc in bullet_points:
        p1 = tf.add_paragraph()
        p1.text = title_txt
        p1.font.bold = True
        p1.font.size = Pt(18)
        p1.font.color.rgb = RGBColor(0, 102, 204)
        p1.level = 0
        p1.space_before = Pt(14)
        
        p_desc = tf.add_paragraph()
        p_desc.text = desc
        p_desc.font.size = Pt(14)
        p_desc.font.color.rgb = RGBColor(60, 60, 60)
        p_desc.level = 0


# SLIDE 2: Planning Dashboard
add_feature_slide(
    "Live Interactive Dashboard",
    "screenshots/dashboard.png",
    [
        ("Intelligent Allocation Matrix", "Replaces messy row checkboxes with a drag-to-select intuitive grid."),
        ("Automated Logic Validation", "Natively blocks incorrect cross-batch selections and avoids human errors."),
        ("Dynamic Live KPI Metrics", "Tracks efficiency and real-time task allocations at a glance."),
        ("Smart Context Menus", "Right-click adaptively reveals relevant actions directly inline.")
    ]
)

# SLIDE 3: User Management & RBAC
add_feature_slide(
    "Role-Based Access Control",
    "screenshots/user_management.png",
    [
        ("Granular Permissions", "Tailors feature availability across Planner, Analyst, and Admin modes."),
        ("Comprehensive Audit Logging", "Provides a comprehensive two-tiered Audit Trail keeping data changes transparent."),
        ("Data Isolation", "Enables Analyst-level data isolation to keep workloads clean and confidential."),
        ("Internal Security", "Fully equipped with JWT-based sessions and password hash verification.")
    ]
)

prs.save("QC_Planner_Presentation.pptx")
print("Presentation successfully saved to QC_Planner_Presentation.pptx.")
