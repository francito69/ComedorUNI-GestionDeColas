import { View, Text, TouchableOpacity, StyleSheet, StatusBar } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import { Feather, Ionicons } from '@expo/vector-icons';
import { Colors } from '../constants/theme';
import styled from 'styled-components/native';

const Container = styled(SafeAreaView)`
  flex: 1;
  background-color: ${Colors.light.background};
`;

const Content = styled.View`
  flex: 1;
  align-items: center;
  justify-content: center;
  padding: 30px;
`;

const ErrorIconContainer = styled.View`
  width: 100px;
  height: 100px;
  background-color: ${Colors.light.maroonExtraLight};
  border-radius: 50px;
  align-items: center;
  justify-content: center;
  margin-bottom: 40px;
`;

const Title = styled.Text`
  font-size: 28px;
  font-weight: 800;
  color: ${Colors.light.text};
  text-align: center;
`;

const Description = styled.Text`
  font-size: 16px;
  color: ${Colors.light.gray};
  text-align: center;
  margin-top: 15px;
  line-height: 24px;
`;

const ButtonContainer = styled.View`
  width: 100%;
  margin-top: 60px;
`;

const RetryButton = styled.TouchableOpacity`
  background-color: ${Colors.light.maroon};
  padding: 18px;
  border-radius: 18px;
  align-items: center;
  width: 100%;
  elevation: 4;
  shadow-color: ${Colors.light.maroon};
  shadow-offset: 0px 4px;
  shadow-opacity: 0.2;
  shadow-radius: 8px;
`;

const RetryButtonText = styled.Text`
  color: white;
  font-size: 16px;
  font-weight: 700;
`;

const HelpButton = styled.TouchableOpacity`
  padding: 18px;
  align-items: center;
  margin-top: 10px;
`;

const HelpButtonText = styled.Text`
  color: ${Colors.light.gray};
  font-size: 14px;
  font-weight: 600;
`;

export default function DeniedScreen() {
  const router = useRouter();

  return (
    <Container>
      <StatusBar barStyle="dark-content" />
      <Content>
        <ErrorIconContainer>
          <Feather name="shield-off" size={45} color={Colors.light.maroon} />
        </ErrorIconContainer>

        <Title>Acceso Denegado</Title>
        <Description>
          Parece que no tienes los permisos necesarios o no estás usando un correo institucional @uni.pe.
        </Description>

        <ButtonContainer>
          <RetryButton onPress={() => router.back()}>
            <RetryButtonText>Volver a Intentar</RetryButtonText>
          </RetryButton>

          <HelpButton>
            <HelpButtonText>Contactar Soporte</HelpButtonText>
          </HelpButton>
        </ButtonContainer>

        <View style={{ marginTop: 40, flexDirection: 'row', alignItems: 'center', opacity: 0.5 }}>
           <Ionicons name="information-circle" size={18} color={Colors.light.gray} />
           <Text style={{ marginLeft: 6, fontSize: 12, color: Colors.light.gray }}>Verifica tu conexión y cuenta</Text>
        </View>
      </Content>
    </Container>
  );
}
