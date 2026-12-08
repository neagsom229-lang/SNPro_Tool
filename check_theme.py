f = open('D:/Project/from Github/Sn_System/SNPro_System/app/templates/base.html')
c = f.read()
f.close()
print 'snpro-theme:', 'snpro-theme' in c
print 'prefersDark:', 'prefersDark' in c
print '\'dark\' in content:', \"'dark'\" in c
print 'stored variable:', 'stored' in c
print 'data-theme attr:', 'data-theme' in c
"