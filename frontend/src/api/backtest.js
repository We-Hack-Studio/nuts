import {authInstance} from "@/axiosService";

export async function getBacktests() {
    return authInstance.get('/backtests/');
}

export async function createBacktest(data) {
    return authInstance.post('/backtests/', data);
}
