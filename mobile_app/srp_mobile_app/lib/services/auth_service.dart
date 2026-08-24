import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

class AuthService extends ChangeNotifier {
  static const String baseUrl = 'https://127.0.0.1:8000';
  final _storage = const FlutterSecureStorage();
  
  String? _token;
  String? _username;
  String? _rol;
  
  String? get token => _token;
  String? get username => _username;
  String? get rol => _rol;
  bool get isAuthenticated => _token != null;

  Future<bool> verificarToken() async {
    final token = await _storage.read(key: 'auth_token');
    if (token == null) return false;
    
    try {
      final response = await http.get(
        Uri.parse('$baseUrl/api/auth/me'),
        headers: {'Authorization': 'Bearer $token'},
      );
      
      if (response.statusCode == 200) {
        _token = token;
        final data = json.decode(response.body);
        _username = data['username'];
        _rol = data['rol'];
        notifyListeners();
        return true;
      }
      
      return false;
    } catch (e) {
      return false;
    }
  }

  Future<bool> login(String username, String password) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/auth/login'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'username': username,
          'password': password,
        }),
      );
      
      if (response.statusCode == 200) {
        final data = json.decode(response.body);
        _token = data['access_token'];
        _username = data['user']['username'];
        _rol = data['user']['rol'];
        
        await _storage.write(key: 'auth_token', value: _token);
        notifyListeners();
        return true;
      }
      
      return false;
    } catch (e) {
      return false;
    }
  }

  Future<void> logout() async {
    await _storage.delete(key: 'auth_token');
    _token = null;
    _username = null;
    _rol = null;
    notifyListeners();
  }

  Map<String, String> getHeaders() {
    return {
      'Authorization': 'Bearer $_token',
      'Content-Type': 'application/json',
    };
  }
}