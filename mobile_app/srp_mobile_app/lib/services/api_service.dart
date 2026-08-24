import 'dart:convert';
import 'dart:io';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';
import 'auth_service.dart';

class ApiService {
  static const String baseUrl = 'https://127.0.0.1:8000';
  final AuthService authService;

  ApiService(this.authService);

  Future<Map<String, dynamic>> reconocerPlaca(File imagen) async {
    try {
      var request = http.MultipartRequest(
        'POST',
        Uri.parse('$baseUrl/reconocer_placa'),
      );
      
      request.headers.addAll(authService.getHeaders());
      request.files.add(
        await http.MultipartFile.fromPath('archivo', imagen.path),
      );
      
      final response = await request.send();
      final responseData = await response.stream.bytesToString();
      
      if (response.statusCode == 200) {
        return json.decode(responseData);
      } else {
        throw Exception('Error: ${response.statusCode}');
      }
    } catch (e) {
      throw Exception('Error al conectar con el servidor: $e');
    }
  }

  Future<Map<String, dynamic>> buscarPlaca(String placa) async {
    try {
      final response = await http.get(
        Uri.parse('$baseUrl/buscar_placa/$placa'),
        headers: authService.getHeaders(),
      );
      
      if (response.statusCode == 200) {
        return json.decode(response.body);
      } else if (response.statusCode == 404) {
        throw Exception('Placa no encontrada');
      } else {
        throw Exception('Error: ${response.statusCode}');
      }
    } catch (e) {
      throw Exception('Error al buscar placa: $e');
    }
  }

  Future<Map<String, dynamic>> registrarColaborador(Map<String, dynamic> data) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/registrar_colaborador'),
        headers: authService.getHeaders(),
        body: json.encode(data),
      );
      
      if (response.statusCode == 200) {
        return json.decode(response.body);
      } else {
        throw Exception('Error: ${response.statusCode}');
      }
    } catch (e) {
      throw Exception('Error al registrar colaborador: $e');
    }
  }
}