import re

with open('/home/deepak/Desktop/AutoFixOps/paper/main.tex', 'r') as f:
    text = f.read()

# Remove comments
text = re.sub(r'%.*', '', text)

# Extract abstract
abstract_match = re.search(r'\\begin\{abstract\}(.*?)\\end\{abstract\}', text, re.DOTALL)
abstract_text = abstract_match.group(1) if abstract_match else ''
abstract_words = len(re.findall(r'\b[A-Za-z0-9_-]+\b', abstract_text))

sections = re.split(r'\\section\*?\{([^}]+)\}', text)
print('=== WORD COUNT ANALYSIS ===')
print(f'Abstract: {abstract_words} words (Target: 200-250)')

total_words = abstract_words
section_targets = {
    'Introduction': '600-800',
    'Related Work': '700-900',
    'Background and Problem Formulation': '300-500',
    'Proposed Methodology': '900-1,200',
    'Experimental Setup': '400-600',
    'Results and Analysis': '800-1,000',
    'Discussion': '300-500',
    'Conclusion and Future Work': '200-300'
}

for i in range(1, len(sections), 2):
    sec_name = sections[i].strip()
    sec_content = sections[i+1]
    
    # Strip latex commands, environments, math
    clean = re.sub(r'\\[a-zA-Z]+(\[[^\]]*\])?(\{[^}]*\})?', ' ', sec_content)
    clean = re.sub(r'[{}\[\]\$\\\\&~_]', ' ', clean)
    words = len(re.findall(r'\b[A-Za-z0-9-]+\b', clean))
    target = section_targets.get(sec_name, 'Optional/Extra')
    print(f'{sec_name}: {words} words (Target: {target})')
    if sec_name in section_targets:
        total_words += words

print('--------------------------------------------')
print(f'Total Core Paper Words (excl. references): {total_words} words (Target: 4,500-5,500)')
