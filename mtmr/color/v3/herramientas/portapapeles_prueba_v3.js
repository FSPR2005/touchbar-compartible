// Ayudante de las pruebas del botón 🎯 Goal (probar_acciones_v3.sh): siembra, vuelca y libera un portapapeles DE PRUEBA, siempre uno con nombre; nunca toca el general.
// Se corre con: /usr/bin/osascript -l JavaScript portapapeles_prueba_v3.js <orden> <nombre> [<archivo>]
//   sembrar-<caso> <nombre> [<archivo>]   deja el portapapeles de ese nombre con un contenido conocido:
//        imagen    una imagen de verdad (PNG y TIFF dibujados aquí) más el texto con formato y sin formato de un texto copiado, y dos archivos copiados (elementos aparte)
//        pesado    <archivo> como imagen PNG y TIFF (para un archivo de varios MB), más tipos raros: RTF, HTML, un tipo propio y la marca de un gestor de contraseñas; y cinco archivos
//        legado    tipos de la API antigua del portapapeles (declareTypes), que no son UTI
//        promesa   un texto y un tipo 'prometido' cuyos datos nadie entrega (no se pueden leer y no vuelven): el único caso en que el portapapeles regresa con un tipo de menos
//        texto     un texto copiado, nada más
//        vacio     nada
//   cuenta-general    el contador de cambios del portapapeles general (no lee su contenido): las pruebas lo miran antes y después para comprobar que no se tocó
//   volcar <nombre>    todos los elementos, todos los tipos y los datos completos (base64): dos volcados iguales son dos portapapeles idénticos
//   resumen <nombre>   lo mismo sin los datos: elemento|tipo|bytes
//   liberar <nombre>   suelta el portapapeles de prueba
ObjC.import('AppKit');

function datosDeTexto(s) { return $(s).dataUsingEncoding($.NSUTF8StringEncoding); }

function elementos(pb) {
    const lista = [];
    const items = pb.pasteboardItems;
    const n = items.isNil() ? 0 : Number(items.count);
    for (let i = 0; i < n; i++) {
        const it = items.objectAtIndex(i);
        const tipos = it.types;
        const fila = [];
        for (let j = 0; j < Number(tipos.count); j++) {
            const t = ObjC.unwrap(tipos.objectAtIndex(j));
            fila.push([t, it.dataForType(t)]);
        }
        lista.push(fila);
    }
    return lista;
}

function volcar(pb, conDatos) {
    const salida = [];
    const todo = elementos(pb);
    salida.push('elementos=' + todo.length);
    todo.forEach(function (fila, i) {
        fila.forEach(function (par) {
            const d = par[1];
            salida.push(i + '|' + par[0] + '|' + (d.isNil() ? 'NIL' : (Number(d.length) + (conDatos ? '|' + ObjC.unwrap(d.base64EncodedStringWithOptions(0)) : ''))));
        });
    });
    return salida.join('\n');
}

// una imagen de 400 x 300 con un degradado, dibujada con AppKit: devuelve {png, tiff}
function imagen() {
    const im = $.NSImage.alloc.initWithSize($.NSMakeSize(400, 300));
    im.lockFocus;
    for (let k = 0; k < 40; k++) {
        $.NSColor.colorWithSRGBRedGreenBlueAlpha(k / 40, 1 - k / 40, 0.5, 1).set;
        $.NSRectFill($.NSMakeRect(k * 10, 0, 10, 300));
    }
    im.unlockFocus;
    const tiff = im.TIFFRepresentation;
    const png = $.NSBitmapImageRep.imageRepWithData(tiff).representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $());
    return { png: png, tiff: tiff };
}

function elemento(tipos) {
    const it = $.NSPasteboardItem.alloc.init;
    tipos.forEach(function (par) { it.setDataForType(par[1], par[0]); });
    return it;
}

function escribir(pb, items) {
    pb.clearContents;
    const arr = $.NSMutableArray.alloc.init;
    items.forEach(function (it) { arr.addObject(it); });
    if (!pb.writeObjects(arr)) throw new Error('no pude sembrar el portapapeles de prueba');
}

function run(argv) {
    const orden = argv[0], nombre = argv[1];
    if (orden === 'cuenta-general') return String($.NSPasteboard.generalPasteboard.changeCount);
    if (!nombre || nombre === 'general') throw new Error('hace falta el nombre de un portapapeles de prueba (nunca el general)');
    const pb = $.NSPasteboard.pasteboardWithName(nombre);
    if (orden === 'volcar') return volcar(pb, true);
    if (orden === 'resumen') return volcar(pb, false);
    if (orden === 'liberar') { pb.releaseGlobally; return 'liberado'; }
    if (orden === 'sembrar-vacio') { pb.clearContents; return 'sembrado vacio'; }
    if (orden === 'sembrar-texto') {
        escribir(pb, [elemento([['public.utf8-plain-text', datosDeTexto('algo que copié antes: ñ ""')]])]);
        return 'sembrado texto';
    }
    if (orden === 'sembrar-imagen') {
        const im = imagen();
        escribir(pb, [
            elemento([['public.png', im.png], ['public.tiff', im.tiff]]),
            elemento([['public.rtf', datosDeTexto('{\\rtf1\\ansi texto con formato}')], ['public.html', datosDeTexto('<b>texto con formato</b>')], ['public.utf8-plain-text', datosDeTexto('texto con formato')]]),
            elemento([['public.file-url', datosDeTexto('file:///tmp/prueba-uno.txt')]]),
            elemento([['public.file-url', datosDeTexto('file:///tmp/prueba-dos.txt')]]),
        ]);
        return 'sembrado imagen';
    }
    if (orden === 'sembrar-pesado') {
        const grande = $.NSData.dataWithContentsOfFile(argv[2]);
        const items = [elemento([['public.png', grande], ['public.tiff', grande], ['public.rtf', datosDeTexto('{\\rtf1 hola}')], ['public.html', datosDeTexto('<b>h</b>')],
                                 ['com.touchbar.prueba.tipo-propio', datosDeTexto('algo')], ['org.nspasteboard.ConcealedType', datosDeTexto('x')]])];
        for (let k = 0; k < 5; k++) items.push(elemento([['public.file-url', datosDeTexto('file:///tmp/prueba-' + k)]]));
        escribir(pb, items);
        return 'sembrado pesado';
    }
    if (orden === 'sembrar-promesa') {
        const tipos = $.NSMutableArray.alloc.init;
        ['public.utf8-plain-text', 'com.touchbar.prueba.promesa'].forEach(function (x) { tipos.addObject($(x)); });
        pb.declareTypesOwner(tipos, $());
        pb.setDataForType(datosDeTexto('texto con una promesa'), 'public.utf8-plain-text');
        return 'sembrado promesa';
    }
    if (orden === 'sembrar-legado') {
        // API antigua (declareTypes / setData): tipos que no son UTI; el sistema los expone como dyn.* o los convierte
        const tipos = $.NSMutableArray.alloc.init;
        ['NSFilenamesPboardType', 'NeXT TIFF v4.0 pasteboard type', 'NSStringPboardType', 'com.touchbar.prueba.dos'].forEach(function (x) { tipos.addObject($(x)); });
        pb.declareTypesOwner(tipos, $());
        pb.setDataForType(datosDeTexto('<?xml version="1.0"?><plist version="1.0"><array><string>/tmp/a</string></array></plist>'), 'NSFilenamesPboardType');
        pb.setDataForType(datosDeTexto('II*'), 'NeXT TIFF v4.0 pasteboard type');
        pb.setDataForType(datosDeTexto('cadena heredada'), 'NSStringPboardType');
        pb.setDataForType(datosDeTexto('dos'), 'com.touchbar.prueba.dos');
        return 'sembrado legado';
    }
    throw new Error('orden desconocida: ' + orden);
}
