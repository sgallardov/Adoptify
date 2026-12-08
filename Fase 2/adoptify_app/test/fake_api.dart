import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:adoptify_app/core/api_client.dart';
import 'package:adoptify_app/core/location_service.dart';
import 'package:adoptify_app/core/photo_service.dart';
import 'package:adoptify_app/core/token_storage.dart';
import 'package:adoptify_app/features/auth/auth_controller.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:latlong2/latlong.dart';

const validToken = 'token-valido';
// Sesión de la cuenta de fundación de prueba
const foundationToken = 'token-fundacion';

const matias = {
  'id': 1,
  'email': 'matias.adopter@gmail.com',
  'rut': '18765432-1',
  'full_name': 'Matías Adoptante',
  'role': 'adopter',
};

// Cuenta de fundación: entra por el mismo login y la app la lleva a su vista
const patitas = {
  'id': 2,
  'email': 'fundacion@adoptify.cl',
  'rut': '20123456-3',
  'full_name': 'Fundación Patitas',
  'role': 'foundation',
};

const luna = {
  'id': 7,
  'foundation_id': 1,
  'foundation_name': 'Fundación Patitas',
  'name': 'Luna',
  'species': 'perro',
  'breed': null,
  'age_months': 18,
  'gender': 'hembra',
  'size': 'mediano',
  'energy_level': 3,
  'description': null,
  'status': 'available',
  'photo_url': null,
  'public_commune': 'Ñuñoa',
  'commune_point': [-33.46, -70.60],
};

final rocky = {...luna, 'id': 8, 'name': 'Rocky', 'status': 'adopted'};

// API simulada con las mismas respuestas que el backend para /auth, /animals y /reports
class FakeApi {
  // El login es obligatorio: por defecto la app abre con la sesión de Matías iniciada.
  // loggedIn: false parte en el login (pruebas de iniciar sesión y registro).
  // asFoundation: true parte con la sesión de la fundación de prueba.
  FakeApi({bool loggedIn = true, bool asFoundation = false})
    : storage = MemoryTokenStorage(
        asFoundation ? foundationToken : (loggedIn ? validToken : null),
      );

  final requests = <http.Request>[];
  final MemoryTokenStorage storage;
  bool offline = false;
  bool animalsFail = false;
  bool reportsFail = false;
  // Los reportes nuevos quedan fuera del radio: /reports/nearby no los devuelve, pero GET /reports/{id} sí
  bool newReportsOutsideRadius = false;
  final _outsideRadius = <int>{};
  bool interestedFail = false;
  bool foundationsFail = false;
  // Nombre y contraseña de Matías: se pueden cambiar desde el Perfil
  String matiasName = matias['full_name'] as String;
  String matiasPassword = 'Adoptante2026';
  // Matías eliminó su cuenta desde el Perfil (DELETE /users/me)
  bool accountDeleted = false;
  String? matiasPhone;
  // Verificación en dos pasos de Matías (HU-I). El código bueno es 123456; 999999 simula uno vencido.
  bool twoFactor = false;
  // Postulación a hogar temporal de Matías (HU-B): null hasta que postula, como en el backend
  Map<String, dynamic>? fosterApplication;
  // Postulaciones de adopción del adoptante (HU-AC), de la más reciente a la más antigua
  List<Map<String, dynamic>> myApplications = [];
  bool withdrawFails = false;
  // Perfil que edita la fundación con sesión (GET y PUT /foundations/me)
  String? foundationDescription = 'Rescatamos perros y gatos de la calle.';
  String? foundationPhoto;
  // Socios de las fundaciones (HU-F): el CRUD privado trabaja sobre la fundación 1, como /foundations/me.
  // Cada uno: id, foundation_id, name, contribution (texto), joined_at, is_public.
  final members = <Map<String, dynamic>>[];
  bool membersFail = false;
  // Formulario "Quiero adoptar": null hasta que se guarda, como en el backend
  Map<String, dynamic>? adoptionProfile;
  // Respuesta de POST /uploads: null devuelve la URL de la foto; si no, ese código de error
  int? uploadStatus;
  // Ids marcados con el corazón en el match
  final favorites = <int>{};
  // Animales que gestiona la fundación: PATCH /animals/{id} los actualiza aquí (pestañas por estado, HU-Y)
  final managedAnimals = <Map<String, dynamic>>[{...luna}, {...rocky}];
  // Tarjetas extra del match (por ejemplo, una poco compatible)
  final extraMatchCards = <Map<String, dynamic>>[];
  List<Map<String, dynamic>> get _allMatchCards => [..._matchCards, ...extraMatchCards];
  final interestedAnimals = <Map<String, dynamic>>[
    {
      'animal_id': 7,
      'animal_name': 'Luna',
      'animal_status': 'available',
      'interested': [
        {'user_id': 1, 'full_name': 'Matías Adoptante', 'favorited_at': '2026-11-10T15:30:00Z', 'match_score': 82.5},
        {'user_id': 2, 'full_name': 'Ana Sin Ficha', 'favorited_at': '2026-11-09T10:00:00Z', 'match_score': null},
      ],
    },
    {
      'animal_id': 8,
      'animal_name': 'Rocky',
      'animal_status': 'adopted',
      'interested': <Map<String, dynamic>>[],
    },
  ];
  final reports = <Map<String, dynamic>>[
    {
      'id': 1,
      'species': 'perro',
      'size': 'mediano',
      'weight_kg': 12.5,
      'color': 'Café',
      'features': 'Collar rojo',
      'conditions': ['herido', 'desnutrido'],
      'behaviors': ['asustado'],
      'description': 'Perro café con collar rojo cerca del paradero',
      'photo_url': null,
      'status': 'reported',
      'latitude': -33.44,
      'longitude': -70.66,
      'created_at': '2026-10-28T15:30:00Z',
      'distance_km': 2.5,
    },
  ];

  // Comentarios por reporte y "me enteré": los de otros vecinos y los de la cuenta de prueba
  final comments = <int, List<Map<String, dynamic>>>{
    1: [
      {
        'id': 1,
        'body': 'Lo vi hace un rato cerca del paradero',
        'created_at': '2026-11-02T23:13:00Z',
        'mine': false,
      },
    ],
  };
  final otherLikes = <int, int>{1: 2};

  // Chat de Matías (HU-G2): la fundación le abrió una conversación y le escribió primero
  bool conversationsFail = false;
  final conversations = <Map<String, dynamic>>[
    {'id': 5, 'foundation_id': 1, 'foundation_name': 'Fundación Patitas', 'user_id': 1,
     'user_name': 'Matías Adoptante', 'created_at': '2026-11-15T12:00:00Z'},
  ];
  // "mine" no se guarda: depende de quién mira (Matías o la fundación)
  final chatMessages = <int, List<Map<String, dynamic>>>{
    5: [
      {'id': 1, 'body': '¡Hola Matías! ¿Te gustaría conocer a Luna?', 'created_at': '2026-11-15T12:05:00Z',
       'from_foundation': true},
    ],
  };
  var _nextMessageId = 100;
  // Hasta qué mensaje leyó cada lado (true = la fundación), como conversation_reads del backend.
  // Matías ya leyó el saludo de la fundación: parte sin mensajes nuevos.
  final lastRead = <bool, Map<int, int>>{false: {5: 1}, true: {}};

  // Mensajes del otro lado posteriores a la última lectura (contador +n)
  int unreadCount(int conversationId, {required bool asFoundation}) {
    final read = lastRead[asFoundation]![conversationId] ?? 0;
    return (chatMessages[conversationId] ?? const [])
        .where((m) => (m['id'] as int) > read && m['from_foundation'] != asFoundation)
        .length;
  }

  void _markRead(int conversationId, int messageId, {required bool asFoundation}) {
    final reads = lastRead[asFoundation]!;
    if ((reads[conversationId] ?? 0) < messageId) reads[conversationId] = messageId;
  }

  // Cuestionario de adopción de la fundación (HU-G3) y los empezados con "Conversar", por id
  final formQuestions = <Map<String, dynamic>>[
    {'label': '¿Vives en casa o departamento?', 'kind': 'choice', 'options': ['Casa', 'Departamento'], 'required': true},
    {'label': '¿Todos en tu hogar están de acuerdo?', 'kind': 'yes_no', 'options': <String>[], 'required': true},
    {'label': 'Cuéntanos de tus mascotas anteriores', 'kind': 'text', 'options': <String>[], 'required': false},
  ];
  final formRequests = <int, Map<String, dynamic>>{};
  var _nextFormId = 1;
  static const questionnaireFinished =
      '¡Gracias por responder! Enviamos tus respuestas a la fundación; te contaremos por aquí cómo sigue tu postulación.';

  // HU-AJ: la fundación rechazó la postulación; el chat queda en solo lectura
  static const chatClosedDetail = 'Esta conversación está cerrada: la postulación fue rechazada.';
  void closeConversation(int conversationId) {
    conversations.firstWhere((c) => c['id'] == conversationId)['closed'] = true;
  }

  // La fundación escribe desde el portal: llega a la app en la siguiente vuelta del sondeo
  void foundationWrites(int conversationId, String body) {
    chatMessages[conversationId]!.add({'id': _nextMessageId++, 'body': body, 'created_at': '2026-11-15T12:30:00Z',
      'from_foundation': true});
  }

  // "Conversar" desde los interesados de una mascota: como el backend, el cuestionario empieza una sola vez
  // por persona y mascota, y no si hay otro a medias en la conversación. Devuelve el id o null.
  int? startQuestionnaire(int conversationId, int animalId) {
    final existing = formRequests.values.where((form) => form['conversation_id'] == conversationId);
    if (formQuestions.isEmpty ||
        existing.any((form) => form['animal_id'] == animalId || form['answered_at'] == null)) {
      return null;
    }
    final form = <String, dynamic>{'id': _nextFormId++, 'conversation_id': conversationId, 'animal_id': animalId,
      'questions': [for (final q in formQuestions) {...q}], 'answers': <Object?>[], 'answered_at': null};
    formRequests[form['id'] as int] = form;
    chatMessages[conversationId]!.add({'id': _nextMessageId++, 'from_foundation': true, 'automatic': true,
      'body': '¡Hola, Matías! Gracias por tu interés en Luna. Antes de seguir, te haremos '
          '${formQuestions.length} preguntas cortas para conocerte. Responde aquí mismo.',
      'created_at': '2026-11-15T12:40:00Z'});
    _askQuestion(form, 0);
    return form['id'] as int;
  }

  void _askQuestion(Map<String, dynamic> form, int index) {
    final question = (form['questions'] as List<dynamic>)[index] as Map<String, dynamic>;
    chatMessages[form['conversation_id']]!.add({'id': _nextMessageId++, 'body': question['label'],
      'created_at': '2026-11-15T12:41:00Z', 'from_foundation': true, 'automatic': true, 'kind': 'question',
      'form_id': form['id'], 'index': index});
  }

  Map<String, dynamic> _messageJson(Map<String, dynamic> message, {required bool asFoundation}) {
    final form = formRequests[message['form_id']];
    final index = message['index'] as int?;
    final question = form == null || index == null ? null : (form['questions'] as List<dynamic>)[index] as Map<String, dynamic>;
    return {
      'id': message['id'], 'body': message['body'], 'created_at': message['created_at'],
      'from_foundation': message['from_foundation'],
      // Los mensajes automáticos no son de nadie: ni Matías ni la fundación los ven como propios
      'mine': message['automatic'] != true && message['from_foundation'] == asFoundation,
      'kind': message['kind'] ?? 'text',
      'question': question == null || message['kind'] != 'question' ? null : {
        'form_id': form!['id'], 'animal_id': form['animal_id'], 'index': index, 'total': (form['questions'] as List).length,
        'kind': question['kind'], 'options': question['options'], 'required': question['required'],
      },
    };
  }

  String? _answerError(Map<String, dynamic> question, Object? answer) {
    if (answer is String && answer.trim().isEmpty) {
      answer = null;
    }
    if (answer == null) {
      return question['required'] == true ? 'Esta pregunta es obligatoria.' : null;
    }
    if (question['kind'] == 'yes_no' && answer is! bool) return 'Responde sí o no.';
    if (question['kind'] == 'choice' && !(question['options'] as List).contains(answer)) return 'Elige una de las alternativas.';
    return null;
  }

  Map<String, dynamic> _conversationJson(Map<String, dynamic> conversation, {required bool asFoundation}) {
    final messages = chatMessages[conversation['id']] ?? const [];
    final last = messages.isEmpty ? null : messages.last;
    return {
      ...conversation,
      'unread_count': unreadCount(conversation['id'] as int, asFoundation: asFoundation),
      'last_message': last == null
          ? null
          : {'body': last['body'], 'created_at': last['created_at'], 'from_foundation': last['from_foundation']},
    };
  }
  final myLikes = <int>{};

  late final AuthController auth = AuthController(
    ApiClient(
      tokenStorage: storage,
      httpClient: MockClient(_handle),
      baseUrl: 'http://api',
    ),
  );

  Future<http.Response> _handle(http.Request request) async {
    requests.add(request);
    if (offline) throw http.ClientException('sin conexión');
    // La foto llega como multipart, no como JSON
    if (request.url.path == '/uploads') {
      if (request.headers['Authorization'] != 'Bearer $validToken')
        return _json(401, {'detail': 'Not authenticated'});
      if (uploadStatus == 415)
        return _json(415, {
          'detail': 'El archivo no es una imagen válida. Usa JPG o PNG.',
        });
      return _json(201, {'url': 'http://api/uploads/foto.png'});
    }
    final body = request.body.isEmpty
        ? <String, dynamic>{}
        : jsonDecode(request.body) as Map<String, dynamic>;
    final loggedIn = request.headers['Authorization'] == 'Bearer $validToken';

    // Lectura de un reporte y acciones de la fundación (HU-C), con los mismos errores que el backend
    final mark = RegExp(r'^/reports/(\d+)(?:/(seen|taken|status))?$').firstMatch(request.url.path);
    if (mark != null) {
      final index = reports.indexWhere((report) => report['id'] == int.parse(mark.group(1)!));
      if (index == -1) return _json(404, {'detail': 'Reporte no encontrado.'});
      if (mark.group(2) == null) return _json(200, reports[index]);
      if (request.headers['Authorization'] != 'Bearer $foundationToken') {
        return _json(403, {'detail': 'Solo una fundación vinculada puede gestionar reportes.'});
      }
      final report = reports[index];
      if (report['status'] == 'resolved') {
        return _json(409, {'detail': 'Un reporte resuelto no admite nuevas marcas.'});
      }
      final owner = report['taken_by_foundation_id'];
      if (mark.group(2) == 'status') {
        if (owner != 1) return _json(403, {'detail': 'Solo la fundación que tomó el caso puede resolverlo.'});
        reports[index] = {...report, 'status': 'resolved'};
      } else if (mark.group(2) == 'seen') {
        reports[index] = {...report, 'seen_at': '2026-11-03T10:00:00Z'};
      } else if (request.method == 'PUT') {
        if (owner != null && owner != 1) return _json(409, {'detail': 'Otra fundación ya tomó este reporte.'});
        reports[index] = {
          ...report,
          'status': 'in_rescue',
          'taken_by_foundation_id': 1,
          'foundation_name': 'Fundación Patitas',
          'taken_at': '2026-11-03T10:00:00Z',
        };
      } else {
        if (owner != 1) {
          return _json(403, {'detail': 'Solo la fundación que tomó el caso puede deshacerlo.'});
        }
        reports[index] = {
          ...report,
          'status': 'reported',
          'taken_by_foundation_id': null,
          'foundation_name': null,
          'taken_at': null,
        };
      }
      return _json(200, reports[index]);
    }

    // Detalle público por id (enlaces recargables /animales/:id y /fundaciones/:id)
    final byId = RegExp(r'^/(animals|foundations)/(\d+)$').firstMatch(request.url.path);
    if (byId != null) {
      final id = int.parse(byId.group(2)!);
      if (byId.group(1) == 'animals') {
        final found = [luna, rocky].where((animal) => animal['id'] == id);
        return found.isEmpty ? _json(404, {'detail': 'Animal no encontrado.'}) : _json(200, found.first);
      }
      if (id != 1) return _json(404, {'detail': 'Fundación no encontrada.'});
      return _json(200, {
        'id': 1, 'name': 'Fundación Patitas', 'description': foundationDescription,
        'address': 'Av. Siempre Viva 123', 'commune': 'Providencia', 'city': 'Santiago',
        'phone': '+56 9 1111 2222', 'email': 'hola@patitas.cl', 'is_verified': true,
        'photo_url': foundationPhoto, 'latitude': -33.43, 'longitude': -70.61, 'animals': [luna],
      });
    }

    // Comentarios anónimos y "me enteré" de un reporte
    final social = RegExp(r'^/reports/(\d+)/(comments|likes)$')
        .firstMatch(request.url.path);
    if (social != null) {
      final reportId = int.parse(social.group(1)!);
      if (!reports.any((report) => report['id'] == reportId))
        return _json(404, {'detail': 'Reporte no encontrado.'});
      final writing = request.method != 'GET';
      if (writing && !loggedIn)
        return _json(401, {'detail': 'Not authenticated'});
      if (social.group(2) == 'comments') {
        final list = comments.putIfAbsent(reportId, () => []);
        if (writing) {
          final comment = {
            'id': list.length + 1,
            'body': (body['body'] as String).trim(),
            'created_at': '2026-11-02T23:30:00Z',
            'mine': true,
          };
          list.add(comment);
          return _json(201, _comment(comment, loggedIn));
        }
        return _json(200, [
          for (final comment in list) _comment(comment, loggedIn),
        ]);
      }
      if (request.method == 'PUT') myLikes.add(reportId);
      if (request.method == 'DELETE') myLikes.remove(reportId);
      final liked = loggedIn && myLikes.contains(reportId);
      return _json(200, {
        'count': (otherLikes[reportId] ?? 0) + (liked ? 1 : 0),
        'liked': liked,
      });
    }

    // Socios: público (solo nombre y fecha de los marcados) y CRUD privado de la fundación con sesión
    final publicMembers = RegExp(r'^/foundations/(\d+)/members/public$').firstMatch(request.url.path);
    if (publicMembers != null) {
      final foundationId = int.parse(publicMembers.group(1)!);
      return _json(200, [
        for (final member in members)
          if (member['foundation_id'] == foundationId && member['is_public'] == true)
            {'name': member['name'], 'joined_at': member['joined_at']},
      ]);
    }
    final privateMembers = RegExp(r'^/foundations/me/members(?:/(\d+))?$').firstMatch(request.url.path);
    if (privateMembers != null) {
      if (request.headers['Authorization'] != 'Bearer $foundationToken') {
        return _json(403, {'detail': 'Solo una cuenta de fundación puede gestionar sus socios.'});
      }
      if (membersFail) return _json(503, {'detail': 'No se pudo consultar los socios.'});
      final id = privateMembers.group(1) == null ? null : int.parse(privateMembers.group(1)!);
      Map<String, dynamic> fields() => {
        'name': (body['name'] as String).trim(),
        'contribution': body['contribution'],
        'joined_at': body['joined_at'],
        'is_public': body['is_public'],
      };
      switch (request.method) {
        case 'POST':
          final member = {'id': members.length + 100, 'foundation_id': 1, ...fields()};
          members.insert(0, member);
          return _json(201, member);
        case 'PUT':
          final index = members.indexWhere((m) => m['id'] == id);
          if (index == -1) return _json(404, {'detail': 'No encontramos ese socio.'});
          members[index] = {...members[index], ...fields()};
          return _json(200, members[index]);
        case 'DELETE':
          members.removeWhere((m) => m['id'] == id);
          return http.Response('', 204);
      }
      return _json(200, [for (final m in members) if (m['foundation_id'] == 1) m]);
    }

    if (request.url.path == '/adoption-applications/mine') {
      return _json(200, myApplications);
    }
    final applyAnimal = RegExp(r'^/adoption-applications/animals/(\d+)$').firstMatch(request.url.path);
    if (applyAnimal != null && request.method == 'POST') {
      final animalId = int.parse(applyAnimal.group(1)!);
      if (myApplications.any((a) => a['animal_id'] == animalId)) {
        return _json(409, {'detail': 'Ya enviaste una postulación para este animal.'});
      }
      final application = {
        'id': myApplications.length + 1,
        'animal_id': animalId,
        'animal_name': 'Luna',
        'animal_photo_url': null,
        'foundation_name': 'Fundación Patitas',
        'status': 'submitted',
        'created_at': '2026-12-07T10:00:00Z',
      };
      myApplications.insert(0, application);
      return _json(201, application);
    }
    final withdrawApplication = RegExp(r'^/adoption-applications/(\d+)$').firstMatch(request.url.path);
    if (withdrawApplication != null && request.method == 'DELETE') {
      if (withdrawFails) return _json(503, {'detail': 'No se pudo retirar la postulación.'});
      final id = int.parse(withdrawApplication.group(1)!);
      myApplications.removeWhere((a) => a['id'] == id);
      return http.Response('', 204);
    }

    final editAnimal = RegExp(r'^/animals/(\d+)$').firstMatch(request.url.path);
    if (editAnimal != null && request.method == 'PATCH') {
      if (request.headers['Authorization'] != 'Bearer $foundationToken') {
        return _json(403, {'detail': 'Tu cuenta no puede gestionar animales.'});
      }
      final id = int.parse(editAnimal.group(1)!);
      final index = managedAnimals.indexWhere((animal) => animal['id'] == id);
      if (index == -1) return _json(200, {...luna, ...body});
      // Seguimiento solo se entra desde Adoptado, igual que el backend (HU-Y)
      if (body['status'] == 'follow_up' &&
          managedAnimals[index]['status'] != 'adopted' &&
          managedAnimals[index]['status'] != 'follow_up') {
        return _json(400, {'detail': 'Solo un animal adoptado puede pasar a Seguimiento.'});
      }
      managedAnimals[index] = {...managedAnimals[index], ...body};
      return _json(200, managedAnimals[index]);
    }

    if (request.url.path == '/animals/communes') {
      return _json(200, ['Aysén', 'Providencia', 'Santiago', 'Ñuñoa']);
    }

    // Búsqueda de direcciones: "Av. Grecia" encuentra un punto en Ñuñoa; cualquier otra, nada
    if (request.url.path == '/geocode') {
      if (request.headers['Authorization'] != 'Bearer $foundationToken') {
        return _json(403, {'detail': 'Tu cuenta no puede buscar direcciones.'});
      }
      final query = request.url.queryParameters['q'] ?? '';
      return _json(200, [
        if (query.toLowerCase().contains('grecia'))
          {'label': 'Avenida Grecia, Ñuñoa, Santiago, Chile', 'latitude': -33.4582, 'longitude': -70.6241, 'commune': 'Ñuñoa'},
      ]);
    }

    final interestedIn = RegExp(r'^/animals/(\d+)/interested$').firstMatch(request.url.path);
    if (interestedIn != null) {
      if (request.headers['Authorization'] != 'Bearer $foundationToken') {
        return _json(403, {'detail': 'Tu cuenta no puede gestionar animales.'});
      }
      if (interestedFail) return _json(503, {'detail': 'No se pudieron consultar las personas interesadas.'});
      final id = int.parse(interestedIn.group(1)!);
      final group = interestedAnimals.where((g) => g['animal_id'] == id).firstOrNull;
      return group == null ? _json(404, {'detail': 'Animal no encontrado.'}) : _json(200, group);
    }

    final favorite = RegExp(r'^/animals/(\d+)/favorite$')
        .firstMatch(request.url.path);
    if (favorite != null) {
      if (!loggedIn) return _json(401, {'detail': 'Not authenticated'});
      final id = int.parse(favorite.group(1)!);
      request.method == 'PUT' ? favorites.add(id) : favorites.remove(id);
      return http.Response('', 204);
    }

    // Chat (HU-G2): participan Matías y la fundación de prueba; cualquier otra cuenta recibe 404, como en el backend
    final asFoundation = request.headers['Authorization'] == 'Bearer $foundationToken';
    final inChat = loggedIn || asFoundation;
    final chat = RegExp(r'^/conversations/(\d+)/(messages|forms/(\d+)/answer)$').firstMatch(request.url.path);
    if (chat != null) {
      final conversationId = int.parse(chat.group(1)!);
      final messages = chatMessages[conversationId];
      if (!inChat || messages == null) return _json(404, {'detail': 'Conversación no encontrada.'});
      // Responder la pregunta pendiente del cuestionario (HU-G3)
      final closed = conversations.any((c) => c['id'] == conversationId && c['closed'] == true);
      if (chat.group(3) != null) {
        if (asFoundation) return _json(403, {'detail': 'Solo quien postula puede responder el cuestionario.'});
        if (closed) return _json(409, {'detail': chatClosedDetail});
        final form = formRequests[int.parse(chat.group(3)!)];
        if (form == null || form['conversation_id'] != conversationId) {
          return _json(404, {'detail': 'Cuestionario no encontrado.'});
        }
        if (form['answered_at'] != null) return _json(409, {'detail': 'Ya respondiste todas las preguntas.'});
        final answers = form['answers'] as List<Object?>;
        final questions = form['questions'] as List<dynamic>;
        final question = questions[answers.length] as Map<String, dynamic>;
        var answer = body['answer'];
        final error = _answerError(question, answer);
        if (error != null) return _json(422, {'detail': error});
        if (answer is String) answer = answer.trim();
        if (answer == '') answer = null;
        answers.add(answer);
        final before = messages.length;
        messages.add({'id': _nextMessageId++, 'from_foundation': false, 'kind': 'answer', 'form_id': form['id'],
          'created_at': '2026-11-15T12:45:00Z',
          'body': answer == null ? 'Prefiero no responder' : answer is bool ? (answer ? 'Sí' : 'No') : answer});
        if (answers.length < questions.length) {
          _askQuestion(form, answers.length);
        } else {
          form['answered_at'] = '2026-11-15T12:50:00Z';
          messages.add({'id': _nextMessageId++, 'from_foundation': true, 'automatic': true,
            'body': questionnaireFinished, 'created_at': '2026-11-15T12:50:00Z'});
        }
        _markRead(conversationId, messages.last['id'] as int, asFoundation: false);
        return _json(201, [for (final m in messages.sublist(before)) _messageJson(m, asFoundation: false)]);
      }
      if (request.method == 'POST') {
        // HU-AJ: un chat cerrado no acepta mensajes
        if (closed) return _json(409, {'detail': chatClosedDetail});
        final message = <String, dynamic>{'id': _nextMessageId++, 'body': (body['body'] as String).trim(),
          'created_at': '2026-11-15T12:20:00Z', 'from_foundation': asFoundation};
        messages.add(message);
        _markRead(conversationId, message['id'] as int, asFoundation: asFoundation);
        return _json(201, _messageJson(message, asFoundation: asFoundation));
      }
      final after = int.tryParse(request.url.queryParameters['after_id'] ?? '');
      final delivered = [for (final m in messages) if (after == null || (m['id'] as int) > after) m];
      // Como el backend: entregar los mensajes deja el chat leído hasta el último
      if (delivered.isNotEmpty) _markRead(conversationId, delivered.last['id'] as int, asFoundation: asFoundation);
      return _json(200, [for (final m in delivered) _messageJson(m, asFoundation: asFoundation)]);
    }
    if (request.url.path == '/conversations/unread') {
      if (!inChat) return _json(401, {'detail': 'Inicia sesión para continuar.'});
      final total = conversations.fold<int>(
          0, (sum, c) => sum + unreadCount(c['id'] as int, asFoundation: asFoundation));
      return _json(200, {'total': total});
    }
    if (request.url.path == '/conversations') {
      if (!inChat) return _json(200, <Object>[]);
      if (request.method == 'POST') {
        if (!asFoundation) return _json(403, {'detail': 'Solo una fundación puede abrir una conversación.'});
        final userId = body['user_id'] as int;
        final animalId = body['animal_id'] as int?;
        final existing = conversations.where((c) => c['user_id'] == userId);
        final conversation = existing.isNotEmpty ? existing.first : <String, dynamic>{'id': 6 + conversations.length,
          'foundation_id': 1, 'foundation_name': 'Fundación Patitas', 'user_id': userId, 'user_name': 'Persona interesada',
          'created_at': '2026-11-15T13:00:00Z'};
        if (existing.isEmpty) {
          conversations.add(conversation);
          chatMessages[conversation['id'] as int] = [];
        }
        // Como el backend: "Conversar" reabre un chat cerrado por un rechazo
        conversation['closed'] = false;
        if (animalId != null) startQuestionnaire(conversation['id'] as int, animalId);
        return _json(existing.isEmpty ? 201 : 200, _conversationJson(conversation, asFoundation: true));
      }
      if (conversationsFail) return _json(503, {'detail': 'No se pudieron cargar las conversaciones.'});
      return _json(200, [for (final c in conversations) _conversationJson(c, asFoundation: asFoundation)]);
    }

    switch (request.url.path) {
      // Login único: sin account_type, entra cualquier cuenta con su rol
      case '/auth/login':
        if (body['email'] == matias['email'] &&
            body['password'] == 'Adoptante2026') {
          if (twoFactor) return _json(202, _challenge('login-1'));
          return _json(200, {
            'access_token': validToken,
            'token_type': 'bearer',
            'role': 'adopter',
          });
        }
        if (body['email'] == patitas['email'] &&
            body['password'] == 'Fundacion2026') {
          return _json(200, {
            'access_token': foundationToken,
            'token_type': 'bearer',
            'role': 'foundation',
          });
        }
        return _json(401, {'detail': 'Correo o contraseña incorrectos'});
      case '/foster-applications':
        if (request.headers['Authorization'] != 'Bearer $validToken') {
          return _json(403, {'detail': 'Solo las cuentas de adoptante pueden postular como hogar temporal.'});
        }
        if (fosterApplication != null) {
          return _json(409, {'detail': 'Ya tienes una postulación. Puedes editarla.'});
        }
        fosterApplication = {'id': 1, ...body, 'status': 'pending'};
        return _json(201, fosterApplication);
      case '/foster-applications/me':
        if (request.headers['Authorization'] != 'Bearer $validToken') {
          return _json(401, {'detail': 'Token inválido o expirado'});
        }
        if (request.method == 'DELETE') {
          fosterApplication = null;
          return http.Response('', 204);
        }
        if (request.method == 'PUT') {
          if (fosterApplication?['status'] != 'pending') {
            return _json(409, {'detail': 'Tu postulación ya fue revisada por una fundación y no se puede editar.'});
          }
          fosterApplication = {...fosterApplication!, ...body};
        }
        return _json(200, fosterApplication);
      case '/auth/change-password':
        if (!loggedIn) return _json(401, {'detail': 'Inicia sesión para continuar.'});
        // Contraseña actual incorrecta: 400 y no 401, como el backend (la sesión no se cierra)
        if (body['current_password'] != matiasPassword) {
          return _json(400, {'detail': 'La contraseña actual no es correcta.'});
        }
        matiasPassword = body['new_password'] as String;
        return http.Response('', 204);
      case '/users/me':
        if (request.method != 'DELETE') return _json(405, {'detail': 'Method Not Allowed'});
        if (!loggedIn) return _json(401, {'detail': 'Inicia sesión para continuar.'});
        // Contraseña incorrecta: 400 y no 401, como el backend (la sesión no se cierra)
        if (body['password'] != matiasPassword) return _json(400, {'detail': 'La contraseña no es correcta.'});
        accountDeleted = true;
        return http.Response('', 204);
      case '/auth/verify-code':
        return switch (body['code']) {
          '123456' => _json(200, {'access_token': validToken, 'token_type': 'bearer', 'role': 'adopter'}),
          '999999' => _json(401, {'detail': 'El código venció. Inicia sesión otra vez para recibir un código nuevo.'}),
          _ => _json(401, {'detail': 'El código no es correcto. Te quedan 4 intentos.'}),
        };
      case '/auth/resend-code':
        return _json(202, _challenge('${body['challenge_id']}-nuevo'));
      case '/auth/two-factor/enable':
        return _json(202, _challenge('enable-1'));
      case '/auth/two-factor/confirm':
        if (body['code'] != '123456') {
          return _json(400, {'detail': 'El código no es correcto. Te quedan 4 intentos.'});
        }
        twoFactor = true;
        return _json(200, {...matias, 'two_factor_enabled': true});
      case '/auth/two-factor/disable':
        if (body['password'] != 'Adoptante2026') {
          return _json(400, {'detail': 'La contraseña no es correcta.'});
        }
        twoFactor = false;
        return _json(200, {...matias, 'two_factor_enabled': false});
      case '/auth/register':
        if (body['email'] == matias['email'])
          return _json(409, {'detail': 'Ya existe un usuario con ese correo'});
        return _json(201, {
          ...matias,
          'email': body['email'],
          'full_name': body['full_name'],
        });
      case '/auth/me':
        final authorization = request.headers['Authorization'];
        if (request.method == 'PATCH' && authorization == 'Bearer $validToken') {
          final name = (body['full_name'] as String).trim();
          if (name.length < 2) {
            return _json(422, {'detail': [{'loc': ['body', 'full_name'], 'msg': 'Nombre: debe tener al menos 2 caracteres.', 'type': 'string_too_short'}]});
          }
          matiasName = name;
          if (body.containsKey('phone')) {
            final digits = (body['phone'] as String).replaceAll(RegExp(r'[\s\-().]'), '');
            matiasPhone = digits.isEmpty ? null : '+56${digits.substring(digits.length - 9)}';
          }
        }
        if (authorization == 'Bearer $validToken') {
          return _json(200, {...matias, 'full_name': matiasName, 'phone': matiasPhone, 'two_factor_enabled': twoFactor});
        }
        if (authorization == 'Bearer $foundationToken')
          return _json(200, patitas);
        return _json(401, {'detail': 'Token inválido o expirado'});
      case '/animals':
        if (animalsFail)
          return _json(503, {'detail': 'No se pudo consultar los animales.'});
        return _json(200, [luna, rocky]);
      case '/animals/management':
        if (request.headers['Authorization'] != 'Bearer $foundationToken') {
          return _json(403, {'detail': 'Tu cuenta no puede gestionar animales.'});
        }
        return _json(200, managedAnimals);
      case '/animals/interested':
        if (request.headers['Authorization'] != 'Bearer $foundationToken') {
          return _json(403, {'detail': 'Tu cuenta no puede gestionar animales.'});
        }
        if (interestedFail) return _json(503, {'detail': 'No se pudieron consultar las personas interesadas.'});
        return _json(200, interestedAnimals);
      case '/animals/match':
        if (!loggedIn) return _json(401, {'detail': 'Not authenticated'});
        if (adoptionProfile == null)
          return _json(404, {
            'detail':
                "Completa 'Quiero adoptar' en tu perfil para ver tu match.",
          });
        return _json(200, _allMatchCards);
      case '/animals/favorites':
        if (!loggedIn) return _json(401, {'detail': 'Not authenticated'});
        return _json(200, [
          for (final card in _allMatchCards)
            if (favorites.contains(card['id'])) card,
        ]);
      case '/animals/nearby':
        if (animalsFail)
          return _json(503, {'detail': 'No se pudo consultar los animales.'});
        return _json(200, [luna]);
      case '/users/me/adoption-profile':
        if (request.headers['Authorization'] != 'Bearer $validToken')
          return _json(401, {'detail': 'Not authenticated'});
        if (request.method == 'PUT') adoptionProfile = body;
        return _json(200, adoptionProfile);
      // El mapa pide las cercanas a /veterinaries; /veterinary-clinics sigue como alias, igual que en el backend
      case '/veterinaries':
      case '/veterinary-clinics':
        return _json(200, [
          {
            'id': 1, 'name': 'Clínica Urgencias Vet', 'address': 'Av. Grecia 100', 'commune': 'Ñuñoa',
            'phone': '+56 2 2222 3333', 'opening_hours': '24/7', 'emergency': true,
            'latitude': -33.455, 'longitude': -70.605,
          },
          {
            'id': 2, 'name': 'Veterinaria del Barrio', 'address': null, 'commune': null,
            'phone': null, 'opening_hours': 'Mo-Fr 09:00-19:00', 'emergency': false,
            'latitude': -33.47, 'longitude': -70.63,
          },
        ]);
      case '/foundations/me':
        if (request.headers['Authorization'] != 'Bearer $foundationToken') {
          return _json(403, {'detail': 'Solo una cuenta de fundación puede editar su perfil.'});
        }
        if (request.method == 'PUT') {
          final description = (body['description'] as String? ?? '').trim();
          if (description.length < 20) {
            return _json(422, {'detail': [{'msg': 'Value error, La descripción debe tener al menos 20 caracteres.'}]});
          }
          foundationDescription = description;
          foundationPhoto = body['photo_url'] as String?;
        }
        return _json(200, {
          'id': 1, 'name': 'Fundación Patitas', 'description': foundationDescription,
          'address': 'Av. Siempre Viva 123', 'commune': 'Providencia', 'city': 'Santiago',
          'phone': '+56 9 1111 2222', 'email': 'hola@patitas.cl', 'is_verified': true,
          'photo_url': foundationPhoto, 'latitude': -33.43, 'longitude': -70.61, 'animals': [luna],
        });
      case '/foundations':
        if (foundationsFail)
          return _json(503, {
            'detail': 'No se pudo consultar las fundaciones.',
          });
        return _json(200, _nearestFirst(request.url.queryParameters, [
          {
            'id': 1,
            'name': 'Fundación Patitas',
            'description': 'Rescatamos perros y gatos de la calle.',
            'address': 'Av. Siempre Viva 123',
            'commune': 'Providencia',
            'city': 'Santiago',
            'phone': '+56 9 1111 2222',
            'email': 'hola@patitas.cl',
            'is_verified': true,
            'latitude': -33.43,
            'longitude': -70.61,
            'animals': [luna],
          },
          {
            'id': 2,
            'name': 'Refugio Sin Casos',
            'description': null,
            'address': null,
            'commune': null,
            'city': 'Valparaíso',
            'phone': null,
            'email': 'refugio@ejemplo.cl',
            'is_verified': false,
            'latitude': null,
            'longitude': null,
            'animals': [],
          },
          {
            'id': 3,
            'name': 'Huellas del Sur',
            'description':
                'Rescatamos, rehabilitamos y buscamos hogares responsables.',
            'address': null,
            'commune': 'La Florida',
            'city': 'Santiago',
            'phone': null,
            'email': 'hola@huellasdelsur.cl',
            'is_verified': true,
            'latitude': null,
            'longitude': null,
            'animals': [
              {
                ...luna,
                'id': 12,
                'name': 'Mora',
                'species': 'gato',
                'age_months': 14,
                'size': 'pequeño',
                'public_commune': 'La Florida',
                'photo_url': 'https://images.unsplash.com/photo-1514888286974-6c03e2ca1dba',
              },
              {
                ...luna,
                'id': 13,
                'name': 'Bruno',
                'age_months': 30,
                'size': 'grande',
                'public_commune': 'La Florida',
                'photo_url':
                    'https://images.unsplash.com/photo-1558788353-f76d92427f16',
              },
              // Tercera mascota: la franja de fotos se llena y se prueba que no se desborde
              {
                ...luna,
                'id': 14,
                'name': 'Canela',
                'age_months': 8,
                'size': 'pequeño',
                'public_commune': 'La Florida',
              },
            ],
          },
          {
            'id': 4,
            'name': 'Patitas de Cerro',
            'description': 'Red vecinal de rescate y adopción en la costa.',
            'address': null,
            'commune': 'Valparaíso',
            'city': 'Valparaíso',
            'phone': null,
            'email': 'contacto@patitascerro.cl',
            'is_verified': true,
            'latitude': -33.0472,
            'longitude': -71.6127,
            'animals': [
              {
                ...luna,
                'id': 14,
                'name': 'Toto',
                'age_months': 9,
                'size': 'pequeño',
                'public_commune': 'Valparaíso',
                'photo_url': 'https://images.unsplash.com/photo-1583511655857-d19b40a7a54e',
              },
            ],
          },
          {
            'id': 5,
            'name': 'Bigotes Libres',
            'description':
                'Especialistas en gatos que necesitan una segunda oportunidad.',
            'address': null,
            'commune': 'Ñuñoa',
            'city': 'Santiago',
            'phone': null,
            'email': 'hola@bigoteslibres.cl',
            'is_verified': false,
            'latitude': null,
            'longitude': null,
            'animals': [
              {
                ...luna,
                'id': 15,
                'name': 'Nube',
                'species': 'gato',
                'age_months': 6,
                'size': 'pequeño',
                'public_commune': 'Ñuñoa',
                'photo_url': 'https://images.unsplash.com/photo-1495360010541-f48722b34f7d',
              },
              {
                ...luna,
                'id': 16,
                'name': 'Simón',
                'species': 'gato',
                'age_months': 36,
                'size': 'mediano',
                'public_commune': 'Ñuñoa',
                'photo_url': 'https://images.unsplash.com/photo-1518791841217-8f162f1e1131',
              },
            ],
          },
          {
            'id': 6,
            'name': 'Refugio El Arrayán',
            'description':
                'Cuidado temporal y rehabilitación de perros mayores.',
            'address': null,
            'commune': 'Puente Alto',
            'city': 'Santiago',
            'phone': null,
            'email': 'equipo@elarrayan.cl',
            'is_verified': true,
            'latitude': null,
            'longitude': null,
            'animals': [
              {
                ...luna,
                'id': 17,
                'name': 'Canela',
                'age_months': 84,
                'size': 'mediano',
                'public_commune': 'Puente Alto',
                'photo_url': 'https://images.unsplash.com/photo-1587300003388-59208cc962cb',
              },
            ],
          },
          {
            'id': 7,
            'name': 'Rescate Horizonte',
            'description':
                'Un equipo de voluntariado que acompaña rescates urgentes.',
            'address': null,
            'commune': 'Concepción',
            'city': 'Concepción',
            'phone': null,
            'email': 'hola@rescatehorizonte.cl',
            'is_verified': false,
            'latitude': null,
            'longitude': null,
            'animals': [
              {
                ...luna,
                'id': 18,
                'name': 'Kira',
                'age_months': 18,
                'size': 'mediano',
                'public_commune': 'Concepción',
                'photo_url': 'https://images.unsplash.com/photo-1537151608828-ea2b11777ee8',
              },
            ],
          },
          {
            'id': 8,
            'name': 'Casa Michi',
            'description':
                'Hogar temporal para gatos rescatados y socialización felina.',
            'address': null,
            'commune': 'Quilicura',
            'city': 'Santiago',
            'phone': null,
            'email': 'equipo@casamichi.cl',
            'is_verified': true,
            'latitude': null,
            'longitude': null,
            'animals': [
              {
                ...luna,
                'id': 19,
                'name': 'Olivia',
                'species': 'gato',
                'age_months': 20,
                'size': 'pequeño',
                'public_commune': 'Quilicura',
                'photo_url': 'https://images.unsplash.com/photo-1494256997604-768d1f608cac',
              },
            ],
          },
        ]));
      case '/reports/nearby':
        if (reportsFail) return _json(503, {'detail': 'No se pudo consultar los reportes.'});
        return _json(200, reports.where((report) => !_outsideRadius.contains(report['id'])).toList());
      case '/reports':
        if (request.headers['Authorization'] != 'Bearer $validToken') {
          return _json(401, {'detail': 'Not authenticated'});
        }
        final report = {
          'id': reports.length + 1,
          for (final field in [
            'species',
            'size',
            'weight_kg',
            'color',
            'features',
            'conditions',
            'behaviors',
          ])
            field: body[field],
          'description': body['description'],
          'photo_url': body['photo_url'],
          'status': 'reported',
          'latitude': body['latitude'],
          'longitude': body['longitude'],
          'created_at': '2026-10-29T12:00:00Z',
        };
        reports.add({...report, 'distance_km': 0.1});
        if (newReportsOutsideRadius) _outsideRadius.add(report['id'] as int);
        return _json(201, report);
    }
    return _json(404, {'detail': 'Not Found'});
  }

  // Sin comuna ni coordenadas: la tarjeta del match no muestra dónde está el animal
  static const _matchCards = <Map<String, dynamic>>[
    {
      'id': 7,
      'foundation_name': 'Fundación Patitas',
      'name': 'Luna',
      'species': 'perro',
      'breed': 'Mestiza',
      'age_months': 18,
      'gender': 'hembra',
      'size': 'mediano',
      'energy_level': 3,
      'description': 'Muy cariñosa',
      'photo_url': null,
      'match_score': 100.0,
    },
    {
      'id': 9,
      'foundation_name': 'Fundación Patitas',
      'name': 'Thor',
      'species': 'perro',
      'breed': null,
      'age_months': 60,
      'gender': 'macho',
      'size': 'grande',
      'energy_level': 5,
      'description': null,
      'photo_url': null,
      'match_score': 55.0,
    },
  ];

  // 'mine' marca los escritos con la cuenta de prueba; la API solo lo dice si hay sesión
  Map<String, dynamic> _comment(Map<String, dynamic> comment, bool loggedIn) =>
      {
        'id': comment['id'],
        'body': comment['body'],
        'created_at': comment['created_at'],
        'is_mine': loggedIn && comment['mine'] == true,
      };

  http.Response _json(int status, Object? body) => http.Response.bytes(
    utf8.encode(jsonEncode(body)),
    status,
    headers: {'content-type': 'application/json'},
  );
}

// Como GET /foundations con lat y lng: agrega distance_km, ordena por cercanía y deja al final las sin ubicación
List<Map<String, dynamic>> _nearestFirst(Map<String, String> query, List<Map<String, dynamic>> foundations) {
  final lat = double.tryParse(query['lat'] ?? '');
  final lng = double.tryParse(query['lng'] ?? '');
  if (lat == null || lng == null) return foundations;
  final withDistance = [
    for (final item in foundations)
      {
        ...item,
        'distance_km': item['latitude'] == null
            ? null
            : (const Distance().as(
                        LengthUnit.Meter,
                        LatLng(lat, lng),
                        LatLng(item['latitude'] as double, item['longitude'] as double),
                      ) /
                      100)
                  .round() /
                10,
      },
  ];
  return withDistance
    ..sort((a, b) {
      final da = a['distance_km'] as double?;
      final db = b['distance_km'] as double?;
      if (da == null || db == null) return da == null ? (db == null ? 0 : 1) : -1;
      return da.compareTo(db);
    });
}

// Respuesta 202 de la API: el código se envió a m***s@gmail.com y se puede reenviar en 60 s
Map<String, dynamic> _challenge(String id) => {
      'challenge_id': id,
      'email_hint': 'm***r@gmail.com',
      'expires_in_minutes': 10,
      'resend_in_seconds': 60,
    };

// Ubicación simulada: devuelve un punto fijo o falla con el mensaje indicado
class FakeLocation extends LocationService {
  FakeLocation({this.position = const LatLng(-33.4378, -70.6505), this.error, this.hang = false});

  final LatLng position;
  final String? error;
  // El navegador o el teléfono nunca responden el permiso: la consulta no termina
  final bool hang;

  @override
  Future<LatLng> current() async {
    if (hang) return Completer<LatLng>().future;
    if (error != null) throw LocationException(error!);
    return position;
  }
}

// PNG de 1×1 píxel: suficiente para la vista previa de la foto
final tinyPng = Uint8List.fromList(
  base64Decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==',
  ),
);

// Cámara y galería simuladas: devuelven siempre la misma foto, o null si se cancela
class FakePhotos extends PhotoService {
  FakePhotos({this.cancel = false});

  final bool cancel;
  final sources = <PhotoSource>[];

  @override
  Future<PickedPhoto?> pick(PhotoSource source) async {
    sources.add(source);
    if (cancel) return null;
    return PickedPhoto(bytes: tinyPng, filename: 'perro.png');
  }
}
