import { View, Text, StyleSheet, StatusBar } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Colors } from '../constants/theme';
import styled from 'styled-components/native';
import { Feather, Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';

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

const SuccessCircle = styled.View`
  width: 120px;
  height: 120px;
  border-radius: 60px;
  background-color: ${Colors.light.success};
  align-items: center;
  justify-content: center;
  elevation: 10;
  shadow-color: ${Colors.light.success};
  shadow-offset: 0px 5px;
  shadow-opacity: 0.3;
  shadow-radius: 10px;
  margin-bottom: 40px;
`;

const Title = styled.Text`
  font-size: 32px;
  font-weight: 800;
  color: ${Colors.light.text};
  text-align: center;
`;

const Subtitle = styled.Text`
  font-size: 16px;
  font-weight: 600;
  color: ${Colors.light.gray};
  text-align: center;
  margin-top: 15px;
  line-height: 24px;
`;

const InfoCard = styled.View`
  background-color: ${Colors.light.secondary};
  padding: 25px;
  border-radius: 24px;
  width: 100%;
  margin-top: 50px;
  flex-direction: row;
  align-items: center;
`;

const InfoIconContainer = styled.View`
  width: 50px;
  height: 50px;
  border-radius: 15px;
  background-color: white;
  align-items: center;
  justify-content: center;
`;

const InfoTextContainer = styled.View`
  margin-left: 20px;
`;

const InfoLabel = styled.Text`
  font-size: 12px;
  color: ${Colors.light.gray};
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 1px;
`;

const InfoValue = styled.Text`
  font-size: 20px;
  font-weight: 800;
  color: ${Colors.light.text};
  margin-top: 2px;
`;

export default function RegisteredScreen() {
  return (
    <Container>
      <StatusBar barStyle="dark-content" />
      <Content>
        <LinearGradient
          colors={[Colors.light.success, '#10B981']}
          style={{ width: 120, height: 120, borderRadius: 60, alignItems: 'center', justifyContent: 'center', marginBottom: 40 }}
        >
          <Feather name="check" size={60} color="white" />
        </LinearGradient>

        <Title>¡Ingreso{"\n"}Registrado!</Title>
        <Subtitle>
          Tu acceso ha sido validado correctamente.{"\n"}Disfruta de tu comida.
        </Subtitle>

        <InfoCard>
          <InfoIconContainer>
            <Ionicons name="time" size={28} color={Colors.light.success} />
          </InfoIconContainer>
          <InfoTextContainer>
            <InfoLabel>Hora de registro</InfoLabel>
            <InfoValue>12:35 PM</InfoValue>
          </InfoTextContainer>
        </InfoCard>

        <View style={{ marginTop: 60, opacity: 0.3 }}>
           <Ionicons name="restaurant" size={40} color={Colors.light.gray} />
        </View>
      </Content>
    </Container>
  );
}
