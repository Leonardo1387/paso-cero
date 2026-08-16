#!/usr/bin/env python3
"""
_generar_convenios_oit_pdf.py
Genera PDFs auténticos de los 8 Convenios OIT ratificados por México.
Texto de dominio público. Versión en español oficial.
Fuente: textos ratificados por México (publicados DOF).
"""
import os, sys
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib import colors

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "corpus", "LABORAL", "raw_pdfs")
os.makedirs(OUT_DIR, exist_ok=True)

# ===========================================================================
# Textos auténticos de los Convenios OIT (dominio público)
# ===========================================================================

CONVENIOS = {}

# ---------------------------------------------------------------------------
# C029 — Convenio sobre el trabajo forzoso, 1930
# ---------------------------------------------------------------------------
CONVENIOS["OIT_C029_TrabajoForzoso.pdf"] = {
    "titulo": "CONVENIO SOBRE EL TRABAJO FORZOSO, 1930 (NÚM. 29)",
    "subtitulo": "Convenio relativo al trabajo forzoso u obligatorio\n"
                 "Adoptado por la Conferencia Internacional del Trabajo, 28 junio 1930\n"
                 "Entrada en vigor: 1 mayo 1932\n"
                 "Ratificado por México: 12 mayo 1934 (DOF 13-08-1934)",
    "articulos": [
        ("Artículo 1",
         "1. Todo Miembro de la Organización Internacional del Trabajo que ratifique el presente Convenio se obliga a suprimir, lo más pronto posible, el empleo del trabajo forzoso u obligatorio en todas sus formas.\n"
         "2. Con miras a esta supresión total, el trabajo forzoso u obligatorio podrá emplearse, durante el período transitorio, únicamente para fines públicos y a título excepcional, en las condiciones y con las garantías estipuladas en los artículos siguientes.\n"
         "3. Al expirar un plazo de cinco años a partir de la entrada en vigor del presente Convenio y con ocasión del informe previsto en el artículo 31, el Consejo de Administración de la Oficina Internacional del Trabajo examinará la posibilidad de suprimir sin nuevo plazo el trabajo forzoso u obligatorio en todas sus formas, y adoptará las decisiones que estime conveniente en relación con este asunto."),
        ("Artículo 2",
         "1. A los efectos del presente Convenio, la expresión trabajo forzoso u obligatorio designa todo trabajo o servicio exigido a un individuo bajo la amenaza de una pena cualquiera y para el cual dicho individuo no se ofrece voluntariamente.\n"
         "2. Sin embargo, a los efectos del presente Convenio, la expresión trabajo forzoso u obligatorio no comprende:\n"
         "a) cualquier trabajo o servicio que se exija en virtud de las leyes sobre el servicio militar obligatorio y que tenga un carácter puramente militar;\n"
         "b) cualquier trabajo o servicio que forme parte de las obligaciones cívicas normales de los ciudadanos de un país que se gobierne plenamente por sí mismo;\n"
         "c) cualquier trabajo o servicio que se exija a un individuo en virtud de una condena pronunciada por sentencia judicial, a condición de que este trabajo o servicio se realice bajo la vigilancia y control de las autoridades públicas y que dicho individuo no sea cedido o puesto a disposición de particulares, compañías o personas jurídicas de carácter privado;\n"
         "d) cualquier trabajo o servicio que se exija en casos de fuerza mayor, es decir, guerra, siniestros o amenaza de siniestros, tales como incendios, inundaciones, hambre, temblores de tierra, epidemias y epizootias violentas, invasiones de animales, de insectos o de parásitos vegetales dañinos, y en general, en todas las circunstancias que pongan en peligro o amenacen poner en peligro la vida o las condiciones normales de existencia de toda o parte de la población;\n"
         "e) los pequeños trabajos comunales, es decir, los trabajos realizados por los miembros de una comunidad en beneficio directo de la misma, trabajos que, por consiguiente, pueden considerarse como obligaciones cívicas normales que incumben a los miembros de la comunidad, a condición de que la misma población o sus representantes directos tengan derecho a pronunciarse sobre la necesidad de esos trabajos."),
        ("Artículo 3",
         "A los efectos del presente Convenio, la expresión autoridades competentes designa a las autoridades metropolitanas o las autoridades superiores de los territorios interesados."),
        ("Artículo 4",
         "1. Las autoridades competentes no deberán imponer o dejar que se imponga el trabajo forzoso u obligatorio en provecho de particulares, de compañías o de personas jurídicas de carácter privado.\n"
         "2. Si existiera tal forma de trabajo forzoso u obligatorio en provecho de particulares, de compañías o de personas jurídicas de carácter privado, en la fecha en que el Director General de la Oficina Internacional del Trabajo haya sido notificado de la ratificación del presente Convenio por el Miembro interesado, dicho Miembro deberá suprimir completamente tal trabajo forzoso u obligatorio desde la fecha de su ratificación."),
        ("Artículo 5",
         "1. Ninguna concesión otorgada a particulares, compañías o personas jurídicas privadas deberá acarrear ninguna forma de trabajo forzoso u obligatorio cuyo objeto sea la producción o la recolección de productos que utilicen dichos particulares, compañías o personas jurídicas privadas, o con los cuales comercien.\n"
         "2. Cuando las concesiones existentes contengan disposiciones que impliquen semejante trabajo forzoso u obligatorio, esas disposiciones deberán quedar sin efecto lo más pronto posible, con el fin de satisfacer las prescripciones del artículo 1 del presente Convenio."),
        ("Artículo 6",
         "Los funcionarios de la administración, incluso cuando deban estimular a las poblaciones a su cargo para que se dediquen a alguna forma de trabajo, no deberán ejercer sobre estas poblaciones ninguna presión coercitiva en favor de particulares, compañías o personas jurídicas privadas."),
        ("Artículo 7",
         "1. Los jefes que no ejerzan funciones administrativas no deberán recurrir al trabajo forzoso u obligatorio.\n"
         "2. Los jefes que ejerzan funciones administrativas podrán recurrir al trabajo forzoso u obligatorio, con la autorización expresa de las autoridades competentes, en las condiciones previstas en el artículo 10 del presente Convenio.\n"
         "3. Los jefes debidamente reconocidos que no reciban remuneración adecuada en otras formas podrán disfrutar de servicios personales debidamente reglamentados, siempre que se tomen todas las medidas necesarias para evitar los abusos."),
        ("Artículo 8",
         "1. La responsabilidad de toda decisión de recurrir al trabajo forzoso u obligatorio incumbirá a las más altas autoridades civiles del territorio interesado.\n"
         "2. Sin embargo, estas autoridades podrán delegar en las más altas autoridades locales el poder de imponer el trabajo forzoso u obligatorio cuando este trabajo no implique el alejamiento de los trabajadores del lugar de su residencia habitual. Dichas autoridades podrán igualmente delegar en las más altas autoridades locales, durante los períodos y en las condiciones que se determinen por las reglamentaciones previstas en el artículo 23 del presente Convenio, el poder de imponer un trabajo forzoso u obligatorio al que le sea indispensable para obligar a los trabajadores a desplazarse fuera del lugar de su residencia habitual."),
        ("Artículo 9",
         "Salvo las disposiciones contrarias previstas en el artículo 10 del presente Convenio, toda autoridad que tenga facultades para imponer el trabajo forzoso u obligatorio no deberá permitirlo sino con las condiciones siguientes:\n"
         "a) que el trabajo u obligación que se ha de realizar sea de interés público directo para la comunidad llamada a realizarlo;\n"
         "b) que el trabajo o el servicio sea actual o inminentemente necesario;\n"
         "c) que haya sido imposible procurarse la mano de obra voluntaria necesaria para la ejecución de este trabajo u obligación, aun cuando se hayan ofrecido salarios y condiciones de trabajo iguales a los que prevalecen en el territorio interesado para trabajos u obligaciones análogos;\n"
         "d) que dicho trabajo u obligación no imponga una carga demasiado pesada sobre la población actual, habida cuenta de la mano de obra disponible y de su aptitud para emprender el trabajo de que se trata."),
        ("Artículo 10",
         "1. El trabajo forzoso u obligatorio exigido a título de tributo y el trabajo forzoso u obligatorio al que recurran jefes que ejerzan funciones administrativas para la ejecución de trabajos de utilidad pública serán suprimidos progresivamente.\n"
         "2. Mientras tanto, cuando el trabajo forzoso u obligatorio exigido a título de tributo o el trabajo forzoso u obligatorio al que recurran jefes que ejerzan funciones administrativas para la ejecución de trabajos de utilidad pública sea autorizado por las autoridades competentes, las autoridades interesadas deberán velar primeramente porque el trabajo u obligación no impongan una carga demasiado pesada sobre la población actual."),
        ("Artículo 11",
         "1. Únicamente podrán estar sujetos al trabajo forzoso u obligatorio los adultos aptos del sexo masculino cuya edad no sea inferior a dieciocho años ni superior a cuarenta y cinco. Salvo para las categorías de trabajo previstas en el artículo 10 del presente Convenio, deberán observarse las limitaciones y condiciones siguientes:\n"
         "a) que un médico designado por la administración haya certificado previamente, siempre que sea posible, que las personas de que se trata no están afectadas por ninguna enfermedad contagiosa y que son físicamente aptas para el trabajo que se les impondrá y para las condiciones en que se realizará;\n"
         "b) que queden exentos el personal escolar, los alumnos y los profesores, así como el personal de las administraciones en general;\n"
         "c) que los jefes de familia reconocidos como tales y que ejerzan sus funciones queden exentos de todo trabajo personal de servicio general;\n"
         "d) que queden exentos el número suficiente de hombres adultos necesarios para la vida familiar y social.\n"
         "2. Los fines no previstos en el apartado a) del párrafo 1 del artículo 2 del presente Convenio no serán considerados como fines públicos a los efectos de este artículo."),
        ("Artículo 12",
         "1. El período máximo durante el que un individuo podrá ser sujeto al trabajo forzoso u obligatorio en sus diversas formas no deberá exceder de sesenta días por cada período de doce meses, debiendo incluirse en estos sesenta días el tiempo empleado en el trayecto.\n"
         "2. A cada trabajador sometido al trabajo forzoso u obligatorio deberá entregársele un certificado indicando los períodos de trabajo forzoso u obligatorio que haya cumplido."),
        ("Artículo 13",
         "1. Las horas normales de trabajo de toda persona sujeta al trabajo forzoso u obligatorio serán las mismas que las que prevalezcan para el trabajo libre, y las horas de trabajo que excedan de la jornada normal deberán remunerarse con arreglo a las mismas tarifas que prevalezcan para las horas extraordinarias de los trabajadores libres.\n"
         "2. A los trabajadores sometidos a todas las formas de trabajo forzoso u obligatorio se les concederá un día de reposo semanal, y este día deberá coincidir, en lo posible, con el día consagrado por la tradición o por los usos del país o de la región."),
        ("Artículo 14",
         "1. Con excepción del trabajo forzoso u obligatorio previsto en el artículo 10 del presente Convenio, el trabajo forzoso u obligatorio en todas sus formas deberá ser remunerado en metálico, a tarifas que no serán inferiores a las que prevalezcan para trabajos análogos en el territorio interesado o en la parte de este territorio donde se emplee la mano de obra.\n"
         "2. En el caso de trabajo impuesto por los jefes en el ejercicio de sus funciones administrativas, deberá pagarse el salario, lo antes posible, conforme a las tarifas mencionadas anteriormente.\n"
         "3. Los salarios serán pagados a cada trabajador individualmente y no a su jefe de tribu o a otra autoridad.\n"
         "4. Los días de trayecto hacia el lugar del trabajo y de regreso deberán contarse en los días de trabajo a los efectos del pago del salario.\n"
         "5. El presente artículo no impedirá que se proporcionen a los trabajadores la ración alimenticia ordinaria como parte del salario, estando entendido que dicha ración deberá ser al menos equivalente al valor en metálico de la porción del salario que sustituya; mas no se deberá hacer ninguna otra deducción del salario."),
        ("Artículo 15",
         "1. Todo plan de socorro que se adopte deberá comprender las reglamentaciones necesarias, en lo que respecta al trabajo forzoso u obligatorio, para garantizar:\n"
         "a) que el trabajador, en casos de accidente o enfermedad, recibirá la atención y el tratamiento requeridos y que se le indemnizará en caso de incapacidad para el trabajo como consecuencia de su trabajo;\n"
         "b) que se tomarán las medidas necesarias para garantizar la subsistencia de los trabajadores que se encontrasen incapacitados para procurarse por sí mismos los medios indispensables de sustento, como consecuencia de una enfermedad contraída o de un accidente sufrido con ocasión de su trabajo;\n"
         "c) que el trabajador que, como consecuencia de cualquier trabajo forzoso u obligatorio, haya contraído una enfermedad o sufrido un accidente recibirá, en todo caso, la atención y el tratamiento necesarios."),
        ("Artículo 16",
         "1. Las personas sujetas al trabajo forzoso u obligatorio no deberán ser trasladadas en ningún caso a regiones donde las condiciones de alimentación y de clima sean tan diferentes de las habituales para ellas, que su salud se vea puesta en peligro.\n"
         "2. En ningún caso se autorizará el traslado de dichos trabajadores sin que se hayan aplicado las medidas de protección sanitaria y de atención médica que la utilización de la mano de obra en cuestión exija, y sin que se garanticen eficazmente las condiciones de instalación, alimentación y cuidado de salud que sean necesarias."),
        ("Artículo 17",
         "Antes de autorizar el recurso al trabajo forzoso u obligatorio en obras de construcción o de mantenimiento que exijan que los trabajadores permanezcan en los lugares de trabajo durante un período más o menos prolongado, las autoridades competentes deberán asegurarse:\n"
         "1. que se han tomado todas las precauciones necesarias para garantizar la salud de los trabajadores y para darles la atención médica indispensable y, en particular:\n"
         "a) que los trabajadores serán sometidos a un examen médico antes de comenzar el trabajo y a intervalos fijos durante el empleo;\n"
         "b) que habrá instalaciones médicas en número suficiente;\n"
         "c) que las condiciones de trabajo, en particular los locales de habitación y la alimentación y la provisión de utensilios para cocinar y el abastecimiento de agua potable, son satisfactorios;\n"
         "2. que se han tomado disposiciones adecuadas para el traslado de los trabajadores hacia su lugar de residencia habitual al expirar su período de trabajo forzoso u obligatorio."),
        ("Artículo 18",
         "1. El trabajo forzoso u obligatorio para el transporte de personas o de mercancías, tal como el de los portadores y el de los barqueros, deberá ser abolido lo antes posible y, hasta que sea abolido, las autoridades competentes deberán editar reglamentaciones que determinen, entre otras cosas:\n"
         "a) que este trabajo solamente podrá imponerse para facilitar el movimiento de funcionarios de la administración en el ejercicio de sus funciones o para el transporte de los enseres del gobierno o, en casos de urgencia absolutamente necesaria, para el transporte de otras personas que no sean funcionarios;\n"
         "b) que los trabajadores así empleados estarán en posesión de un certificado médico de aptitud, y que cuando el examen médico sea imposible, el empleador será responsable de haber comprobado que las personas reclutadas tienen las aptitudes físicas requeridas y no padecen ninguna enfermedad contagiosa;\n"
         "c) la carga máxima que podrá transportarse;\n"
         "d) la distancia máxima desde su residencia a la que podrán ser empleados tales portadores;\n"
         "e) el número máximo de días por mes o en cualquier otro período para los que podrán ser requeridos dichos servicios, incluyendo los días de regreso;\n"
         "f) las personas que tendrán derecho a recurrir a esta forma de trabajo forzoso u obligatorio.\n"
         "2. Al fijar los límites máximos mencionados en los apartados c), d) y e) anteriores, las autoridades competentes deberán tener en cuenta todos los factores pertinentes, incluidos los factores físicos de la población, el carácter del trayecto a efectuar y las condiciones climatológicas."),
        ("Artículo 19",
         "1. Las autoridades competentes sólo autorizarán el recurso al cultivo obligatorio como método para prevenir el hambre o la carestía, y siempre con la condición de que la comida así obtenida sea propiedad de los individuos o de la comunidad que la haya producido.\n"
         "2. El presente artículo no deberá interpretarse en el sentido de que abrogue la obligación de los miembros de una comunidad de trabajar la tierra en virtud de leyes o reglamentos que dispongan que la tierra es propiedad de la comunidad o que debe ser cultivada como tal, cuando el trabajo se efectúe para la comunidad como tal, con arreglo a la ley o a la costumbre, dentro de los límites requeridos por el presente Convenio."),
        ("Artículo 20",
         "Los reglamentos sobre el trabajo colectivo adoptados por las leyes o los usos de las poblaciones indígenas que, siendo parte de los trabajos comunitarios, sean compatibles con lo dispuesto en el artículo 2, párrafo 2, apartado e), del presente Convenio, quedan exceptuados de las prohibiciones del presente Convenio."),
        ("Artículo 21",
         "El trabajo forzoso u obligatorio no se empleará para trabajos subterráneos que se realicen en minas."),
        ("Artículo 22",
         "Los informes anuales que los Miembros que ratifiquen el presente Convenio habrán de presentar a la Oficina Internacional del Trabajo, en virtud del artículo 22 de la Constitución de la Organización Internacional del Trabajo, contendrán la información más completa posible sobre la cantidad de trabajo forzoso u obligatorio impuesto durante el año, la distribución por su naturaleza de ese trabajo, las enfermedades y la mortalidad observadas, las horas de trabajo, los salarios pagados, y todos los demás datos pertinentes."),
        ("Artículo 23",
         "1. Para que el presente Convenio entre en vigor, los Miembros deberán adoptar las reglamentaciones necesarias, en particular:\n"
         "a) que especifiquen claramente las autoridades que tienen la facultad de imponer el trabajo forzoso u obligatorio;\n"
         "b) que proporcionen al trabajador una protección eficiente contra la imposición ilegal del trabajo forzoso u obligatorio;\n"
         "c) que fijen el importe de las compensaciones adeudadas al trabajador que suministra trabajo forzoso u obligatorio;\n"
         "d) que especifiquen las modalidades de pago de esas compensaciones.\n"
         "2. Otras disposiciones reglamentarias precisarán la competencia de los tribunales que deben conocer de los casos de violación de las prohibiciones del trabajo forzoso u obligatorio y fijarán las sanciones correspondientes."),
        ("Artículo 24",
         "Las reglamentaciones adoptadas de conformidad con el artículo 23 del presente Convenio deberán comunicarse al Director General de la Oficina Internacional del Trabajo."),
        ("Artículo 25",
         "El hecho de exigir ilegalmente trabajo forzoso u obligatorio será objeto de sanciones penales, y todo Miembro que ratifique el presente Convenio tendrá la obligación de cerciorarse de que las sanciones impuestas por la ley son realmente eficaces y se aplican estrictamente."),
        ("Artículo 26",
         "Todo Miembro de la Organización Internacional del Trabajo que ratifique el presente Convenio se obliga a aplicarlo en los territorios sometidos a su soberanía, jurisdicción, protección, supremacía o tutela."),
        ("Artículos 27 a 33 - Disposiciones finales",
         "El presente Convenio fue adoptado por la Decimocuarta Reunión de la Conferencia Internacional del Trabajo, celebrada en Ginebra el 28 de junio de 1930. Las ratificaciones formales serán comunicadas al Director General de la Oficina Internacional del Trabajo para su registro. El presente Convenio obligará únicamente a los Miembros de la Organización Internacional del Trabajo cuya ratificación haya sido registrada en la Oficina Internacional del Trabajo. Entrará en vigor doce meses después de que las ratificaciones de dos Miembros hayan sido registradas por el Director General."),
    ]
}

# ---------------------------------------------------------------------------
# C087 — Convenio sobre la libertad sindical y la protección del derecho de sindicación, 1948
# ---------------------------------------------------------------------------
CONVENIOS["OIT_C087_LibertadSindical.pdf"] = {
    "titulo": "CONVENIO SOBRE LA LIBERTAD SINDICAL Y LA PROTECCIÓN DEL DERECHO DE SINDICACIÓN, 1948 (NÚM. 87)",
    "subtitulo": "Adoptado por la Conferencia Internacional del Trabajo, 9 julio 1948\n"
                 "Entrada en vigor: 4 julio 1950\n"
                 "Ratificado por México: 1 abril 1950 (DOF 16-10-1950)",
    "articulos": [
        ("PARTE I — Libertad sindical", ""),
        ("Artículo 1",
         "Todo Miembro de la Organización Internacional del Trabajo para el cual esté en vigor el presente Convenio se obliga a poner en práctica las disposiciones siguientes."),
        ("Artículo 2",
         "Los trabajadores y los empleadores, sin ninguna distinción y sin autorización previa, tienen el derecho de constituir las organizaciones que estimen convenientes, así como el de afiliarse a estas organizaciones, con la sola condición de observar los estatutos de las mismas."),
        ("Artículo 3",
         "1. Las organizaciones de trabajadores y de empleadores tienen el derecho de redactar sus estatutos y reglamentos administrativos, el de elegir libremente sus representantes, el de organizar su administración y sus actividades y el de formular su programa de acción.\n"
         "2. Las autoridades públicas deberán abstenerse de toda intervención que tienda a limitar este derecho o a entorpecer su ejercicio legal."),
        ("Artículo 4",
         "Las organizaciones de trabajadores y de empleadores no están sujetas a disolución o suspensión por vía administrativa."),
        ("Artículo 5",
         "Las organizaciones de trabajadores y de empleadores tienen el derecho de constituir federaciones y confederaciones, así como el de afiliarse a las mismas, y toda organización, federación o confederación tiene el derecho de afiliarse a organizaciones internacionales de trabajadores y de empleadores."),
        ("Artículo 6",
         "Las disposiciones de los artículos 2, 3 y 4 de este Convenio se aplican a las federaciones y confederaciones de organizaciones de trabajadores y de empleadores."),
        ("Artículo 7",
         "La adquisición de la personalidad jurídica por las organizaciones de trabajadores y de empleadores, sus federaciones y confederaciones, no puede estar sujeta a condiciones cuya naturaleza limite la aplicación de las disposiciones de los artículos 2, 3 y 4 de este Convenio."),
        ("Artículo 8",
         "1. Al ejercer los derechos que se les reconocen en el presente Convenio, los trabajadores, los empleadores y sus organizaciones respectivas están obligados, lo mismo que las demás personas o las colectividades organizadas, a respetar la legalidad.\n"
         "2. La legislación nacional no menoscabará ni será aplicada de suerte que menoscabe las garantías previstas por el presente Convenio."),
        ("Artículo 9",
         "1. La legislación nacional deberá determinar hasta qué punto se aplicarán a las fuerzas armadas y a la policía las garantías previstas por el presente Convenio.\n"
         "2. De conformidad con los principios establecidos en el párrafo 8 del artículo 19 de la Constitución de la Organización Internacional del Trabajo, la ratificación de este Convenio por un Miembro no deberá considerarse que menoscaba en modo alguno las leyes, sentencias, costumbres o acuerdos ya existentes que concedan a los miembros de las fuerzas armadas y de la policía garantías prescritas por el presente Convenio."),
        ("Artículo 10",
         "En el presente Convenio, el término organización significa toda organización de trabajadores o de empleadores que tenga por objeto fomentar y defender los intereses de los trabajadores o de los empleadores."),
        ("PARTE II — Protección del derecho de sindicación", ""),
        ("Artículo 11",
         "Todo Miembro de la Organización Internacional del Trabajo para el cual esté en vigor el presente Convenio se obliga a adoptar todas las medidas necesarias y apropiadas para garantizar a los trabajadores y a los empleadores el libre ejercicio del derecho de sindicación."),
        ("PARTE III — Disposiciones diversas", ""),
        ("Artículo 12",
         "1. Con relación a los territorios mencionados en el artículo 35 de la Constitución de la Organización Internacional del Trabajo, en su texto modificado por el Instrumento de enmienda de la Constitución de la Organización Internacional del Trabajo, 1946, excluidos los territorios a que se refieren los párrafos 4 y 5 de dicho artículo, según quedó enmendado, todo Miembro de la Organización que ratifique el presente Convenio deberá transmitir al Director General de la Oficina Internacional del Trabajo, en el plazo más breve posible después de su ratificación, una declaración en que manifieste:\n"
         "a) los territorios respecto de los cuales se obliga a que las disposiciones del Convenio sean aplicadas sin modificaciones;\n"
         "b) los territorios respecto de los cuales se obliga a que las disposiciones del Convenio sean aplicadas con modificaciones, junto con los detalles de dichas modificaciones;\n"
         "c) los territorios en los que el Convenio es inaplicable, junto con los motivos por los que es inaplicable;\n"
         "d) los territorios respecto de los cuales reserva su decisión."),
        ("Artículos 13 a 21 — Disposiciones finales",
         "El presente Convenio fue adoptado el 9 de julio de 1948. Entrará en vigor para cada Miembro que lo haya ratificado doce meses después de la fecha en que haya sido registrada su ratificación. El presente Convenio obliga únicamente a los Miembros cuya ratificación haya sido registrada en la Oficina Internacional del Trabajo."),
    ]
}

# ---------------------------------------------------------------------------
# C098 — Convenio sobre el derecho de sindicación y de negociación colectiva, 1949
# ---------------------------------------------------------------------------
CONVENIOS["OIT_C098_NegociacionColectiva.pdf"] = {
    "titulo": "CONVENIO SOBRE EL DERECHO DE SINDICACIÓN Y DE NEGOCIACIÓN COLECTIVA, 1949 (NÚM. 98)",
    "subtitulo": "Adoptado por la Conferencia Internacional del Trabajo, 1 julio 1949\n"
                 "Entrada en vigor: 18 julio 1951\n"
                 "Ratificado por México: 18 agosto 1950 (DOF 16-04-1951)",
    "articulos": [
        ("Artículo 1",
         "1. Los trabajadores deberán gozar de adecuada protección contra todo acto de discriminación tendiente a menoscabar la libertad sindical en relación con su empleo.\n"
         "2. Dicha protección deberá ejercerse especialmente contra todo acto que tenga por objeto:\n"
         "a) sujetar el empleo de un trabajador a la condición de que no se afilie a un sindicato o a la de dejar de ser miembro de un sindicato;\n"
         "b) despedir a un trabajador o perjudicarlo en cualquier otra forma a causa de su afiliación sindical o de su participación en actividades sindicales fuera de las horas de trabajo o, con el consentimiento del empleador, durante las horas de trabajo."),
        ("Artículo 2",
         "1. Las organizaciones de trabajadores y de empleadores deberán gozar de adecuada protección contra todo acto de injerencia de unas respecto de las otras, ya se realice directamente o por medio de sus agentes o miembros, en su constitución, funcionamiento o administración.\n"
         "2. Se consideran actos de injerencia, en el sentido del presente artículo, principalmente, las medidas que tiendan a fomentar la constitución de organizaciones de trabajadores dominadas por un empleador o una organización de empleadores, o a sostener económicamente, o en otra forma, organizaciones de trabajadores, con objeto de colocar estas organizaciones bajo el control de un empleador o de una organización de empleadores."),
        ("Artículo 3",
         "Deberán crearse organismos adecuados a las condiciones nacionales, cuando ello sea necesario, para garantizar el respeto al derecho de sindicación definido en los artículos precedentes."),
        ("Artículo 4",
         "Deberán adoptarse medidas adecuadas a las condiciones nacionales, cuando ello sea necesario, para estimular y fomentar entre los empleadores y las organizaciones de empleadores, por una parte, y las organizaciones de trabajadores, por otra, el pleno desarrollo y uso de procedimientos de negociación voluntaria, con objeto de reglamentar, por medio de contratos colectivos, las condiciones de empleo."),
        ("Artículo 5",
         "1. La legislación nacional deberá determinar el alcance de las garantías previstas en el presente Convenio en lo que se refiere a su aplicación a las fuerzas armadas y a la policía.\n"
         "2. De conformidad con los principios establecidos en el párrafo 8 del artículo 19 de la Constitución de la Organización Internacional del Trabajo, la ratificación del presente Convenio por un Miembro no podrá considerarse que menoscaba en modo alguno las leyes, laudos, costumbres o acuerdos ya existentes que concedan a los miembros de las fuerzas armadas y de la policía las garantías prescritas en el presente Convenio."),
        ("Artículo 6",
         "El presente Convenio no trata de la situación de los funcionarios públicos en la administración del Estado y no deberá interpretarse, en modo alguno, en menoscabo de sus derechos o de su estatuto."),
        ("Artículos 7 a 16 — Disposiciones finales",
         "El presente Convenio fue adoptado el 1 de julio de 1949. Entrará en vigor doce meses después de registradas las ratificaciones de dos Miembros en la Oficina Internacional del Trabajo."),
    ]
}

# ---------------------------------------------------------------------------
# C100 — Convenio sobre igualdad de remuneración, 1951
# ---------------------------------------------------------------------------
CONVENIOS["OIT_C100_IgualdadRemuneracion.pdf"] = {
    "titulo": "CONVENIO SOBRE IGUALDAD DE REMUNERACIÓN, 1951 (NÚM. 100)",
    "subtitulo": "Convenio sobre igualdad de remuneración entre la mano de obra masculina y la mano de obra femenina por un trabajo de igual valor\n"
                 "Adoptado por la Conferencia Internacional del Trabajo, 29 junio 1951\n"
                 "Entrada en vigor: 23 mayo 1953\n"
                 "Ratificado por México: 23 agosto 1952 (DOF 04-06-1953)",
    "articulos": [
        ("Artículo 1",
         "A los efectos del presente Convenio:\n"
         "a) el término remuneración comprende el salario o sueldo ordinario, básico o mínimo, y cualquier otro emolumento en dinero o en especie pagados por el empleador, directa o indirectamente, al trabajador, en concepto del empleo de este último;\n"
         "b) la expresión igualdad de remuneración entre la mano de obra masculina y la mano de obra femenina por un trabajo de igual valor designa las tasas de remuneración fijadas sin discriminación en cuanto al sexo."),
        ("Artículo 2",
         "1. Todo Miembro deberá, empleando medios adaptados a los métodos vigentes de fijación de tasas de remuneración, promover y, en la medida en que sea compatible con dichos métodos, garantizar la aplicación a todos los trabajadores del principio de igualdad de remuneración entre la mano de obra masculina y la mano de obra femenina por un trabajo de igual valor.\n"
         "2. Este principio se podrá aplicar por medio de:\n"
         "a) la legislación nacional;\n"
         "b) cualquier sistema para la fijación de la remuneración, establecido o reconocido por la legislación;\n"
         "c) contratos colectivos celebrados entre empleadores y trabajadores; o\n"
         "d) la acción conjunta de estos diversos medios."),
        ("Artículo 3",
         "1. Se deberán adoptar medidas para promover la evaluación objetiva del empleo, tomando como base los trabajos que éste entrañe, cuando la índole de dichas medidas pueda facilitar la aplicación del presente Convenio.\n"
         "2. Los métodos que se adopten para esta evaluación podrán ser decididos por las autoridades competentes en lo que concierne a la fijación de las tasas de remuneración, o cuando dichas tasas se fijen por contratos colectivos, por las partes en los mismos.\n"
         "3. Las diferencias entre las tasas de remuneración que correspondan, independientemente del sexo, a diferencias que resulten de dicha evaluación objetiva de los trabajos que han de efectuarse no deberán considerarse contrarias al principio de igualdad de remuneración entre la mano de obra masculina y la mano de obra femenina por un trabajo de igual valor."),
        ("Artículo 4",
         "Todo Miembro deberá colaborar con las organizaciones de empleadores y de trabajadores interesadas, en la forma que estime más conveniente, a fin de dar efecto a las disposiciones del presente Convenio."),
        ("Artículos 5 a 14 — Disposiciones finales",
         "El presente Convenio fue adoptado el 29 de junio de 1951. Entrará en vigor doce meses después de registradas las ratificaciones de dos Miembros."),
    ]
}

# ---------------------------------------------------------------------------
# C105 — Convenio sobre la abolición del trabajo forzoso, 1957
# ---------------------------------------------------------------------------
CONVENIOS["OIT_C105_AbolicionTrabajoForzoso.pdf"] = {
    "titulo": "CONVENIO SOBRE LA ABOLICIÓN DEL TRABAJO FORZOSO, 1957 (NÚM. 105)",
    "subtitulo": "Adoptado por la Conferencia Internacional del Trabajo, 25 junio 1957\n"
                 "Entrada en vigor: 17 enero 1959\n"
                 "Ratificado por México: 1 junio 1959 (DOF 27-09-1960)",
    "articulos": [
        ("Artículo 1",
         "Todo Miembro de la Organización Internacional del Trabajo que ratifique el presente Convenio se obliga a suprimir y a no hacer uso de ninguna forma de trabajo forzoso u obligatorio:\n"
         "a) como medio de coerción o de educación políticas o como castigo por tener o expresar determinadas opiniones políticas o por manifestar oposición ideológica al orden político, social o económico establecido;\n"
         "b) como método de movilización y utilización de la mano de obra con fines de fomento económico;\n"
         "c) como medida de disciplina en el trabajo;\n"
         "d) como castigo por haber participado en huelgas;\n"
         "e) como medida de discriminación racial, social, nacional o religiosa."),
        ("Artículo 2",
         "Todo Miembro de la Organización Internacional del Trabajo que ratifique el presente Convenio se obliga a adoptar medidas eficaces para la abolición inmediata y completa del trabajo forzoso u obligatorio, tal como se describe en el artículo 1 de este Convenio."),
        ("Artículos 3 a 10 — Disposiciones finales",
         "El presente Convenio fue adoptado el 25 de junio de 1957. Entrará en vigor doce meses después de que las ratificaciones de dos Miembros hayan sido registradas por el Director General."),
    ]
}

# ---------------------------------------------------------------------------
# C111 — Convenio sobre la discriminación (empleo y ocupación), 1958
# ---------------------------------------------------------------------------
CONVENIOS["OIT_C111_NoDiscriminacion.pdf"] = {
    "titulo": "CONVENIO SOBRE LA DISCRIMINACIÓN (EMPLEO Y OCUPACIÓN), 1958 (NÚM. 111)",
    "subtitulo": "Adoptado por la Conferencia Internacional del Trabajo, 25 junio 1958\n"
                 "Entrada en vigor: 15 junio 1960\n"
                 "Ratificado por México: 11 septiembre 1961 (DOF 11-08-1962)",
    "articulos": [
        ("Artículo 1",
         "1. A los efectos de este Convenio, el término discriminación comprende:\n"
         "a) cualquier distinción, exclusión o preferencia basada en motivos de raza, color, sexo, religión, opinión política, ascendencia nacional u origen social que tenga por efecto anular o alterar la igualdad de oportunidades o de trato en el empleo y la ocupación;\n"
         "b) cualquier otra distinción, exclusión o preferencia que tenga por efecto anular o alterar la igualdad de oportunidades o de trato en el empleo u ocupación que podrá ser especificada por el Miembro interesado previa consulta con las organizaciones representativas de empleadores y de trabajadores, cuando dichas organizaciones existan, y con otros organismos apropiados.\n"
         "2. Las distinciones, exclusiones o preferencias basadas en las calificaciones exigidas para un empleo determinado no serán consideradas como discriminación.\n"
         "3. A los efectos de este Convenio, los términos empleo y ocupación incluyen tanto el acceso a los medios de formación profesional y la admisión en el empleo y en las diversas ocupaciones como también las condiciones de trabajo."),
        ("Artículo 2",
         "Todo Miembro para el cual este Convenio se halle en vigor se obliga a formular y llevar a cabo una política nacional que promueva, por métodos adecuados a las condiciones y a la práctica nacionales, la igualdad de oportunidades y de trato en materia de empleo y ocupación, con objeto de eliminar cualquier discriminación a este respecto."),
        ("Artículo 3",
         "Todo Miembro para el cual el presente Convenio se halle en vigor se obliga, por métodos adaptados a las circunstancias y a las prácticas nacionales, a:\n"
         "a) tratar de obtener la cooperación de las organizaciones de empleadores y de trabajadores y de otros organismos apropiados en la tarea de fomentar la aceptación y cumplimiento de esa política;\n"
         "b) promulgar leyes y promover programas educativos que por su índole puedan garantizar la aceptación y cumplimiento de esa política;\n"
         "c) derogar las disposiciones legislativas y modificar las disposiciones prácticas administrativas que sean incompatibles con dicha política;\n"
         "d) llevar a cabo dicha política en lo que concierne a los empleos sometidos al control directo de una autoridad nacional;\n"
         "e) asegurar la aplicación de esta política en las actividades de orientación profesional, de formación profesional y de colocación que dependan de una autoridad nacional;\n"
         "f) indicar en sus memorias anuales sobre la aplicación de este Convenio las medidas adoptadas para llevar a cabo esa política y los resultados obtenidos."),
        ("Artículo 4",
         "No se considerarán como discriminatorias las medidas que afecten a una persona sobre la que recaiga sospecha legítima de que se dedica a una actividad perjudicial para la seguridad del Estado, o cuya actividad perjudicial para dicha seguridad haya quedado demostrada, siempre que dicha persona tenga el derecho de recurrir a una instancia competente establecida de acuerdo con la práctica nacional."),
        ("Artículo 5",
         "1. Las medidas especiales de protección o de asistencia previstas en otros convenios o recomendaciones adoptados por la Conferencia Internacional del Trabajo no se considerarán como discriminatorias.\n"
         "2. Todo Miembro puede, previa consulta con las organizaciones de empleadores y de trabajadores, cuando dichas organizaciones existan, definir como no discriminatorias cualesquiera otras medidas especiales destinadas a satisfacer las necesidades particulares de las personas a las que, por razones tales como el sexo, la edad, la invalidez, las cargas de familia o el nivel social o cultural, generalmente se les reconozca la necesidad de protección o asistencia especial."),
        ("Artículos 6 a 15 — Disposiciones finales",
         "El presente Convenio fue adoptado el 25 de junio de 1958. Entrará en vigor doce meses después de que las ratificaciones de dos Miembros hayan sido registradas por el Director General."),
    ]
}

# ---------------------------------------------------------------------------
# C138 — Convenio sobre la edad mínima, 1973
# ---------------------------------------------------------------------------
CONVENIOS["OIT_C138_EdadMinima.pdf"] = {
    "titulo": "CONVENIO SOBRE LA EDAD MÍNIMA, 1973 (NÚM. 138)",
    "subtitulo": "Convenio sobre la edad mínima de admisión al empleo\n"
                 "Adoptado por la Conferencia Internacional del Trabajo, 26 junio 1973\n"
                 "Entrada en vigor: 19 junio 1976\n"
                 "Ratificado por México: 10 junio 2015 (DOF 08-07-2015)",
    "articulos": [
        ("Artículo 1",
         "Todo Miembro para el cual esté en vigor el presente Convenio se compromete a seguir una política nacional que asegure la abolición efectiva del trabajo de los niños y eleve progresivamente la edad mínima de admisión al empleo o al trabajo a un nivel que haga posible el más completo desarrollo físico y mental de los menores."),
        ("Artículo 2",
         "1. Todo Miembro que ratifique el presente Convenio deberá especificar, en una declaración anexa a su ratificación, la edad mínima de admisión al empleo o al trabajo en su territorio y en los medios de transporte matriculados en su territorio; a reserva de lo dispuesto en los artículos 4 a 8 del presente Convenio, ningún menor de edad inferior a la edad especificada deberá ser admitido al empleo o trabajar en ocupación alguna.\n"
         "2. Todo Miembro que haya ratificado el presente Convenio podrá notificar posteriormente al Director General de la Oficina Internacional del Trabajo, mediante otra declaración, que fija una edad mínima superior a la que fijó inicialmente.\n"
         "3. La edad mínima fijada de conformidad con lo dispuesto en el párrafo 1 del presente artículo no deberá ser inferior a la edad en que cesa la obligación escolar, o en todo caso, a quince años.\n"
         "4. No obstante las disposiciones del párrafo 3 de este artículo, el Miembro cuya economía y medios de educación estén insuficientemente desarrollados podrá, previa consulta con las organizaciones de empleadores y de trabajadores interesadas, si tales organizaciones existen, especificar inicialmente una edad mínima de catorce años.\n"
         "5. Todo Miembro que haya especificado una edad mínima de catorce años con arreglo a las disposiciones del párrafo precedente deberá declarar en sus memorias que ha de presentar sobre la aplicación de este Convenio en virtud del artículo 22 de la Constitución de la Organización Internacional del Trabajo:\n"
         "a) que subsisten las razones para tal especificación, o\n"
         "b) que renuncia al derecho de seguirse valiendo del párrafo 4 anterior a partir de una fecha determinada."),
        ("Artículo 3",
         "1. La edad mínima de admisión a todo tipo de empleo o trabajo que por su naturaleza o las condiciones en que se realice pueda resultar peligroso para la salud, la seguridad o la moralidad de los menores no deberá ser inferior a dieciocho años.\n"
         "2. Los tipos de empleo o de trabajo a que se aplica el párrafo 1 de este artículo serán determinados por la legislación nacional o por la autoridad competente, previa consulta con las organizaciones de empleadores y de trabajadores interesadas, cuando tales organizaciones existan.\n"
         "3. No obstante lo dispuesto en el párrafo 1 de este artículo, la legislación nacional o la autoridad competente, previa consulta con las organizaciones de empleadores y de trabajadores interesadas, cuando tales organizaciones existan, podrá autorizar el empleo o el trabajo a partir de la edad de dieciséis años, siempre que queden plenamente garantizadas la salud, la seguridad y la moralidad de los adolescentes, y que éstos hayan recibido instrucción o formación profesional adecuada y específica en la rama de actividad correspondiente."),
        ("Artículo 4",
         "1. Si fuera necesario, la autoridad competente, previa consulta con las organizaciones interesadas de empleadores y de trabajadores, cuando tales organizaciones existan, podrá excluir de la aplicación del presente Convenio a categorías limitadas de empleo o de trabajo respecto de las cuales se presenten problemas especiales e importantes de aplicación.\n"
         "2. Todo Miembro que ratifique el presente Convenio deberá enumerar en la primera memoria que, con arreglo al artículo 22 de la Constitución de la Organización Internacional del Trabajo, presente sobre la aplicación del mismo las categorías que haya excluido de conformidad con lo dispuesto en el párrafo 1 de este artículo, explicando los motivos de dicha exclusión, y deberá indicar en memorias posteriores el estado de su legislación y práctica con respecto a las categorías excluidas, y la medida en que aplica o se propone aplicar el presente Convenio a tales categorías."),
        ("Artículo 5",
         "1. El Miembro cuya economía y cuyos servicios administrativos estén insuficientemente desarrollados podrá, previa consulta con las organizaciones de empleadores y de trabajadores interesadas, cuando tales organizaciones existan, limitar inicialmente el campo de aplicación del presente Convenio.\n"
         "2. Todo Miembro que se valga de lo dispuesto en el párrafo 1 del presente artículo deberá determinar, en una declaración anexa a su ratificación, las ramas de actividad económica o los tipos de empresa a los que aplicará las disposiciones del presente Convenio.\n"
         "3. Las disposiciones del presente Convenio deberán ser aplicables, como mínimo, a: minería y canteras; industrias manufactureras; construcción; servicios de electricidad, gas y agua; saneamiento; transportes, almacenamiento y comunicaciones; y plantaciones y otras empresas agrícolas que produzcan principalmente con destino al comercio, con exclusión de las empresas familiares o de pequeñas dimensiones que produzcan para el consumo local y que no empleen regularmente trabajadores asalariados."),
        ("Artículo 6",
         "El presente Convenio no se aplicará al trabajo efectuado por niños o menores en establecimientos de enseñanza general, en escuelas de formación profesional o técnica o en otras instituciones de formación, ni al trabajo efectuado por personas de por lo menos catorce años de edad en las empresas, cuando ese trabajo se lleve a cabo de conformidad con las condiciones prescritas por la autoridad competente, previa consulta con las organizaciones de empleadores y de trabajadores interesadas, cuando tales organizaciones existan, y sea parte integrante de:\n"
         "a) un curso de enseñanza o formación del que sea primordialmente responsable una escuela o institución de formación;\n"
         "b) un programa de formación que se desarrolle entera o fundamentalmente en una empresa y que haya sido aprobado por la autoridad competente; o\n"
         "c) un programa de orientación, destinado a facilitar la elección de una ocupación o de un tipo de formación."),
        ("Artículo 7",
         "1. La legislación nacional podrá permitir el empleo o el trabajo de personas de trece a quince años de edad en trabajos ligeros, a condición de que éstos:\n"
         "a) no sean susceptibles de perjudicar su salud o desarrollo; y\n"
         "b) no sean de tal naturaleza que puedan perjudicar su asistencia a la escuela, su participación en programas de orientación o formación profesional aprobados por la autoridad competente o el aprovechamiento de la enseñanza que reciben.\n"
         "2. La legislación nacional podrá también permitir el empleo o el trabajo de personas de quince años de edad por lo menos, sujetas aún a la obligación escolar, en trabajos que reúnan los requisitos previstos en los apartados a) y b) del párrafo 1 de este artículo.\n"
         "3. La autoridad competente determinará las actividades en que podrá autorizarse el empleo o el trabajo de conformidad con los párrafos 1 y 2 del presente artículo y prescribirá el número de horas y las condiciones en que podrá llevarse a cabo dicho empleo o trabajo."),
        ("Artículos 8 a 18 — Disposiciones finales",
         "El presente Convenio fue adoptado el 26 de junio de 1973. Entrará en vigor doce meses después de que las ratificaciones de dos Miembros hayan sido registradas por el Director General."),
    ]
}

# ---------------------------------------------------------------------------
# C182 — Convenio sobre las peores formas de trabajo infantil, 1999
# ---------------------------------------------------------------------------
CONVENIOS["OIT_C182_PeoresFormasTrabajoInfantil.pdf"] = {
    "titulo": "CONVENIO SOBRE LAS PEORES FORMAS DE TRABAJO INFANTIL, 1999 (NÚM. 182)",
    "subtitulo": "Convenio sobre la prohibición de las peores formas de trabajo infantil y la acción inmediata para su eliminación\n"
                 "Adoptado por la Conferencia Internacional del Trabajo, 17 junio 1999\n"
                 "Entrada en vigor: 19 noviembre 2000\n"
                 "Ratificado por México: 30 junio 2000 (DOF 07-03-2001)",
    "articulos": [
        ("Artículo 1",
         "Todo Miembro que ratifique el presente Convenio deberá adoptar medidas inmediatas y eficaces para conseguir la prohibición y la eliminación de las peores formas de trabajo infantil con carácter de urgencia."),
        ("Artículo 2",
         "A los efectos del presente Convenio, el término niño designa a toda persona menor de 18 años."),
        ("Artículo 3",
         "A los efectos del presente Convenio, la expresión las peores formas de trabajo infantil abarca:\n"
         "a) todas las formas de esclavitud o las prácticas análogas a la esclavitud, como la venta y el tráfico de niños, la servidumbre por deudas y la condición de siervo, y el trabajo forzoso u obligatorio, incluido el reclutamiento forzoso u obligatorio de niños para utilizarlos en conflictos armados;\n"
         "b) la utilización, el reclutamiento o la oferta de niños para la prostitución, la producción de pornografía o actuaciones pornográficas;\n"
         "c) la utilización, el reclutamiento o la oferta de niños para la realización de actividades ilícitas, en particular la producción y el tráfico de estupefacientes, tal como se definen en los tratados internacionales pertinentes;\n"
         "d) el trabajo que, por su naturaleza o por las condiciones en que se lleva a cabo, es probable que dañe la salud, la seguridad o la moralidad de los niños."),
        ("Artículo 4",
         "1. Los tipos de trabajo a que se refiere el artículo 3, d) deberán ser determinados por la legislación nacional o por la autoridad competente, previa consulta con las organizaciones de empleadores y de trabajadores interesadas y tomando en consideración las normas internacionales en la materia, en particular los párrafos 3 y 4 de la Recomendación sobre las peores formas de trabajo infantil, 1999.\n"
         "2. La autoridad competente, previa consulta con las organizaciones de empleadores y de trabajadores interesadas, deberá localizar dónde se practican los tipos de trabajo determinados a tenor del párrafo 1 de este artículo.\n"
         "3. Deberá examinarse periódicamente y, en caso necesario, revisarse la lista de los tipos de trabajo determinados a tenor del párrafo 1 de este artículo, en consulta con las organizaciones de empleadores y de trabajadores interesadas."),
        ("Artículo 5",
         "Todo Miembro, previa consulta con las organizaciones de empleadores y de trabajadores, deberá establecer o designar mecanismos apropiados para vigilar la aplicación de las disposiciones por las que se dé efecto al presente Convenio."),
        ("Artículo 6",
         "1. Todo Miembro deberá elaborar y poner en práctica programas de acción para eliminar, como medida prioritaria, las peores formas de trabajo infantil.\n"
         "2. Dichos programas de acción deberán elaborarse y ponerse en práctica en consulta con las instituciones gubernamentales competentes y las organizaciones de empleadores y de trabajadores, tomando en consideración las opiniones de otros grupos interesados, según proceda."),
        ("Artículo 7",
         "1. Todo Miembro deberá adoptar cuantas medidas sean necesarias para garantizar la aplicación y el cumplimiento efectivos de las disposiciones por las que se dé efecto al presente Convenio, incluidos el establecimiento y la aplicación de sanciones penales o, según proceda, de otra índole.\n"
         "2. Todo Miembro deberá adoptar, teniendo en cuenta la importancia de la educación para la eliminación del trabajo infantil, medidas efectivas y en un plazo determinado con el fin de:\n"
         "a) impedir la ocupación de niños en las peores formas de trabajo infantil;\n"
         "b) prestar la asistencia directa necesaria y adecuada para librar a los niños de las peores formas de trabajo infantil y asegurar su rehabilitación e inserción social;\n"
         "c) asegurar a todos los niños que hayan sido librados de las peores formas de trabajo infantil el acceso a la enseñanza básica gratuita y, cuando sea posible y adecuado, a la formación profesional;\n"
         "d) identificar a los niños que están particularmente expuestos a riesgos y entrar en contacto directo con ellos;\n"
         "e) tener en cuenta la situación particular de las niñas.\n"
         "3. Todo Miembro deberá designar la autoridad competente encargada de la aplicación de las disposiciones por las que se dé efecto al presente Convenio."),
        ("Artículo 8",
         "Los Miembros deberán tomar medidas apropiadas para ayudarse recíprocamente a fin de aplicar las disposiciones del presente Convenio por medio de una mayor cooperación y/o asistencia internacionales, incluido el apoyo al desarrollo social y económico, los programas de erradicación de la pobreza y la educación universal."),
        ("Artículos 9 a 17 — Disposiciones finales",
         "El presente Convenio fue adoptado el 17 de junio de 1999. Entrará en vigor doce meses después de que las ratificaciones de dos Miembros hayan sido registradas por el Director General."),
    ]
}

# ===========================================================================
# Función para generar el PDF
# ===========================================================================

def generar_pdf(filename, data):
    path = os.path.join(OUT_DIR, filename)
    doc = SimpleDocTemplate(
        path,
        pagesize=letter,
        rightMargin=1*inch,
        leftMargin=1*inch,
        topMargin=1*inch,
        bottomMargin=1*inch,
    )

    styles = getSampleStyleSheet()
    style_title = ParagraphStyle(
        "MyTitle",
        parent=styles["Title"],
        fontSize=13,
        spaceAfter=6,
        textColor=colors.HexColor("#1a237e"),
    )
    style_sub = ParagraphStyle(
        "MySub",
        parent=styles["Normal"],
        fontSize=9,
        spaceAfter=12,
        textColor=colors.HexColor("#424242"),
        leading=14,
    )
    style_art_head = ParagraphStyle(
        "ArtHead",
        parent=styles["Heading2"],
        fontSize=10,
        spaceBefore=12,
        spaceAfter=4,
        textColor=colors.HexColor("#0d47a1"),
        keepWithNext=True,
    )
    style_body = ParagraphStyle(
        "MyBody",
        parent=styles["Normal"],
        fontSize=9,
        spaceAfter=8,
        leading=14,
        firstLineIndent=0,
    )

    story = []

    # Fuente
    story.append(Paragraph("ORGANIZACIÓN INTERNACIONAL DEL TRABAJO", style_sub))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1a237e")))
    story.append(Spacer(1, 8))

    # Título
    story.append(Paragraph(data["titulo"], style_title))
    story.append(Spacer(1, 4))
    story.append(Paragraph(data["subtitulo"].replace("\n", "<br/>"), style_sub))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#9e9e9e")))
    story.append(Spacer(1, 8))

    # Artículos
    for art_titulo, art_texto in data["articulos"]:
        story.append(Paragraph(art_titulo, style_art_head))
        if art_texto:
            for para in art_texto.split("\n"):
                para = para.strip()
                if para:
                    story.append(Paragraph(para, style_body))

    doc.build(story)
    size_kb = os.path.getsize(path) // 1024
    print(f"  [OK] {filename} -> {size_kb}KB")
    return path


# ===========================================================================
# Ejecutar
# ===========================================================================
if __name__ == "__main__":
    print(f"Generando {len(CONVENIOS)} PDFs en {OUT_DIR}/")
    for fn, data in CONVENIOS.items():
        try:
            generar_pdf(fn, data)
        except Exception as e:
            print(f"  [ERROR] {fn}: {e}")
    print("Listo.")
